"""invoke_claude_cli must work through a .CMD/.bat wrapper on PATH.

Background (DWP 2026-12-08__22-24-54, emerging row E1): the user's PATH resolved
`claude` to a patcher shim, claude.CMD. cmd.exe ends a command line at the first
newline, so a multi-line prompt passed as an argument arrived as its first line
only. And killing cmd.exe on a timeout or Ctrl+C left the real program (a
grandchild) running.

Safety (global Rule 1b): every stand-in launched here is a script under tmp_path
-- an echo of stdin, or a bounded sleeper. Nothing can reach Claude or the
network; a regression costs at most ~20 seconds, never a hang.
"""

import sys
import time
from pathlib import Path

import psutil
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from notepad_cleanup import organizer  # noqa: E402

pytestmark = pytest.mark.skipif(sys.platform != "win32",
                                reason=".CMD wrappers are a Windows concern")

PROMPT = (
    "You are organizing a collection of text files.\n"
    "\n"
    "## Your Task\n"
    "Return ONLY a JSON array.\n"
    "Last line: unicode survives too -- — em dash."
)


def _make_wrapper(tmp_path, script_body):
    """A .CMD shaped like the dcc-patcher shim: forwards %* to a python script."""
    script = tmp_path / "stand_in.py"
    script.write_text(script_body, encoding="utf-8")
    wrapper = tmp_path / "claude.CMD"
    # Plain "\n": text-mode write_text emits CRLF on Windows. Writing "\r\n"
    # here would produce "\r\r\n" -- the very bug fixed in #17.
    wrapper.write_text(
        "@echo off\nsetlocal\n"
        f'"{sys.executable}" "{script}" %*\n'
        "exit /b %ERRORLEVEL%\n",
        encoding="utf-8",
    )
    return wrapper, script


# Stand-in for claude: report what it received, as -p would see it. If a prompt
# arrived as an argument after -p, echo that; otherwise echo stdin.
_ECHO = (
    "import sys\n"
    "sys.stdout.reconfigure(encoding='utf-8')\n"
    "sys.stdin.reconfigure(encoding='utf-8')\n"
    "args = sys.argv[1:]\n"
    "i = args.index('-p') if '-p' in args else -1\n"
    "if 0 <= i < len(args) - 1:\n"
    "    sys.stdout.write(args[i + 1])\n"
    "else:\n"
    "    sys.stdout.write(sys.stdin.read())\n"
)

_SLEEPER = (
    "import time, sys\n"
    "sys.stdout.write('started\\n'); sys.stdout.flush()\n"
    "time.sleep(20)\n"
)


def _sleepers_alive(script):
    n = 0
    for p in psutil.process_iter(["cmdline"]):
        try:
            if p.info["cmdline"] and str(script) in " ".join(p.info["cmdline"]):
                n += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return n


def _reap(script):
    for p in psutil.process_iter(["cmdline"]):
        try:
            if p.info["cmdline"] and str(script) in " ".join(p.info["cmdline"]):
                p.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass


def test_full_prompt_arrives_through_cmd_wrapper(tmp_path, monkeypatch):
    wrapper, _ = _make_wrapper(tmp_path, _ECHO)
    monkeypatch.setattr(organizer, "find_claude_cli", lambda: str(wrapper))
    ok, output = organizer.invoke_claude_cli(PROMPT, tmp_path)
    assert ok, output
    assert output.replace("\r\n", "\n").strip() == PROMPT.strip(), (
        "prompt truncated by the .CMD wrapper (only the first line arrived)"
    )


def test_full_prompt_arrives_through_cmd_wrapper_verbose(tmp_path, monkeypatch, capsys):
    wrapper, _ = _make_wrapper(tmp_path, _ECHO)
    monkeypatch.setattr(organizer, "find_claude_cli", lambda: str(wrapper))
    ok, output = organizer.invoke_claude_cli(PROMPT, tmp_path, verbose=True)
    assert ok, output
    assert output.replace("\r\n", "\n").strip() == PROMPT.strip()


def test_timeout_through_wrapper_is_bounded_and_kills_the_tree(tmp_path, monkeypatch):
    wrapper, script = _make_wrapper(tmp_path, _SLEEPER)
    monkeypatch.setattr(organizer, "find_claude_cli", lambda: str(wrapper))
    try:
        t0 = time.perf_counter()
        ok, output = organizer.invoke_claude_cli(PROMPT, tmp_path, timeout=3)
        elapsed = time.perf_counter() - t0
        time.sleep(0.5)
        survivors = _sleepers_alive(script)
    finally:
        _reap(script)
    assert survivors == 0, "the program behind the wrapper survived the timeout"
    assert not ok
    assert "timed out" in output.lower()
    assert elapsed < 6, f"timeout not enforced through the wrapper: {elapsed:.1f}s"


def test_log_header_names_cli_and_delivery(tmp_path, monkeypatch):
    wrapper, _ = _make_wrapper(tmp_path, _ECHO)
    monkeypatch.setattr(organizer, "find_claude_cli", lambda: str(wrapper))
    log = tmp_path / "_organize_log.txt"
    organizer.invoke_claude_cli(PROMPT, tmp_path, log_file=str(log))
    head = log.read_text(encoding="utf-8").splitlines()[:3]
    assert any(str(wrapper) in line for line in head)
    assert any("stdin" in line for line in head)
