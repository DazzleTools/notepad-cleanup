"""Probe: what does subprocess.run(timeout=...) do when the target is a .CMD wrapper?

Prediction (falsifiable): with a direct child, run() raises TimeoutExpired at ~3s and the
child is gone. With a .CMD wrapper, kill() hits cmd.exe only; the grandchild (here a python
sleeper standing in for claude) keeps the stdout pipe open, so run() either blocks until
the grandchild exits (~20s) or returns while the grandchild survives as an orphan.
Control arm: the sleeper launched directly.
"""
import subprocess, sys, tempfile, time
from pathlib import Path

import psutil  # installed (notepad-search dependency)

tmp = Path(tempfile.mkdtemp())
sleeper = tmp / "sleeper.py"
sleeper.write_text("import time, sys\nprint('started', flush=True)\ntime.sleep(20)\nprint('done')\n",
                   encoding="utf-8")
wrapper = tmp / "fake_claude.CMD"
wrapper.write_text(f'@echo off\r\nsetlocal\r\n"{sys.executable}" "{sleeper}" %*\r\nexit /b %ERRORLEVEL%\r\n',
                   encoding="utf-8")

def sleepers_alive():
    n = 0
    for p in psutil.process_iter(["cmdline"]):
        try:
            if p.info["cmdline"] and str(sleeper) in " ".join(p.info["cmdline"]):
                n += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return n

for label, cmd in (("control (direct)", [sys.executable, str(sleeper)]),
                   ("wrapper (.CMD)", [str(wrapper)])):
    t0 = time.perf_counter()
    try:
        subprocess.run(cmd, capture_output=True, text=True, timeout=3)
        outcome = "returned normally"
    except subprocess.TimeoutExpired:
        outcome = "TimeoutExpired"
    dt = time.perf_counter() - t0
    time.sleep(0.5)
    print(f"{label:18s} {outcome:17s} after {dt:5.1f}s; sleeper processes still alive: {sleepers_alive()}")
    # clean up any orphan so the next arm starts clean
    for p in psutil.process_iter(["cmdline"]):
        try:
            if p.info["cmdline"] and str(sleeper) in " ".join(p.info["cmdline"]):
                p.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
