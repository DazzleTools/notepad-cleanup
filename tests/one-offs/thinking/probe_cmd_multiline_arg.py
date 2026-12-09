"""Probe: does a multi-line argv element survive a .CMD wrapper?

Mimics organize: subprocess.run([wrapper, "-p", <multi-line prompt>]).
The wrapper has the same shape as the dcc-patcher shim: forwards %* to python.
Control arm: the same call made directly to python.exe (no .cmd) must deliver
the whole prompt; if the control also truncates, the probe itself is broken.
"""
import subprocess, sys, tempfile
from pathlib import Path

tmp = Path(tempfile.mkdtemp())
echo_py = tmp / "echo_argv.py"
echo_py.write_text("import sys, json; print(json.dumps(sys.argv[1:]))", encoding="utf-8")
wrapper = tmp / "fake_claude.CMD"
wrapper.write_text(f'@echo off\r\nsetlocal\r\n"{sys.executable}" "{echo_py}" %*\r\nexit /b %ERRORLEVEL%\r\n',
                   encoding="utf-8")

prompt = "Line one: context only.\n\n## Your Task\nReturn ONLY a JSON array."

for label, cmd in (("control (python direct)", [sys.executable, str(echo_py), "-p", prompt]),
                   ("wrapper (.CMD)", [str(wrapper), "-p", prompt])):
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(f"{label:25s} rc={r.returncode}  argv={r.stdout.strip()}")
    if r.stderr.strip():
        print(f"{'':25s} stderr={r.stderr.strip()[:200]}")
