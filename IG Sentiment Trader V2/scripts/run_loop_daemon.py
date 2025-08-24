# scripts/run_loop_daemon.py
from __future__ import annotations
import os
import time
import datetime as dt
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / ".venv" / "Scripts" / "python.exe"
LOGD = ROOT / "data" / "logs"
LOGD.mkdir(parents=True, exist_ok=True)


def run_once() -> int:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    args = [
        str(PY),
        "-m",
        "src.app.cli",
        "run-loop",
        "--config",
        "config\\default.toml",
        "--interval",
        "300",
        "--jitter",
        "30",
        "--max-runs",
        "1",
        "--stop-on-skip",
        "--json",
    ]
    log = LOGD / f"run_loop_{dt.datetime.now().strftime('%Y-%m-%d')}.log"
    with open(log, "a", encoding="utf-8") as lf:
        lf.write(dt.datetime.now().strftime("%H:%M:%S") + " start\n")
        p = subprocess.run(args, cwd=ROOT, env=env, text=True, capture_output=True)
        lf.write(p.stdout)
        if p.stderr:
            lf.write(p.stderr)
        lf.write(
            dt.datetime.now().strftime("%H:%M:%S")
            + (" end ok\n" if p.returncode == 0 else f" ERROR rc={p.returncode}\n")
        )
    return p.returncode


def main():
    # Mon–Fri, 09:00–17:00 local, every ~5 minutes for ~8 hours.
    interval_s = 300
    end_time = (
        dt.datetime.now().replace(hour=17, minute=0, second=0, microsecond=0)
        if dt.datetime.now().hour < 17
        else dt.datetime.now()
    )
    while True:
        now = dt.datetime.now()
        if now.weekday() >= 5:  # 5,6 = Sat, Sun
            time.sleep(60)
            continue
        if now.hour < 9:
            time.sleep(60)
            continue
        if now >= end_time:
            break
        run_once()
        time.sleep(interval_s)
    # exit after the window


if __name__ == "__main__":
    os.chdir(ROOT)
    main()
