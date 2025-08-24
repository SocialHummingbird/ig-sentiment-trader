from __future__ import annotations
import os
import sys
import subprocess
import datetime as dt
from pathlib import Path


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def venv_python(root: Path) -> Path:
    return root / ".venv" / "Scripts" / "python.exe"


def log_path(root: Path) -> Path:
    d = root / "data" / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"run_loop_{dt.datetime.now().strftime('%Y-%m-%d')}.log"


def run_once() -> int:
    root = repo_root()
    os.chdir(root)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root)

    py = venv_python(root)
    args = [
        str(py),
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
        "--epic",
        "IX.D.SPTRD.IFS.IP",
        "--json",
    ]

    logf = log_path(root)
    with open(logf, "a", encoding="utf-8") as lf:
        lf.write(dt.datetime.now().strftime("%H:%M:%S") + " start\n")
        proc = subprocess.run(args, cwd=root, env=env, text=True, capture_output=True)

        # Write to log
        lf.write(proc.stdout)
        if proc.stderr:
            lf.write(proc.stderr)
        lf.write(
            dt.datetime.now().strftime("%H:%M:%S")
            + (" end ok\n" if proc.returncode == 0 else f" ERROR rc={proc.returncode}\n")
        )

    # Also print to console
    if proc.stdout:
        print(proc.stdout, end="")
    if proc.stderr:
        print(proc.stderr, file=sys.stderr, end="")

    return proc.returncode


if __name__ == "__main__":
    sys.exit(run_once())
