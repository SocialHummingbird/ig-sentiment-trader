from __future__ import annotations
import sys
import subprocess
import ctypes
import time
from pathlib import Path

TASK = "IG_Sentiment_Trader_RunLoop"
REPO = Path(__file__).resolve().parents[1]
PY = REPO / ".venv" / "Scripts" / "python.exe"
RUN = REPO / "scripts" / "run_loop_runner.py"
LOGF = REPO / "data" / "logs" / f"run_loop_{time.strftime('%Y-%m-%d')}.log"


def shortpath(p: Path) -> str:
    buf = ctypes.create_unicode_buffer(260)
    rv = ctypes.windll.kernel32.GetShortPathNameW(str(p), buf, 260)  # type: ignore[attr-defined]
    return str(p) if rv == 0 else buf.value


def _exec(args: list[str]) -> int:
    p = subprocess.run(args, check=False, capture_output=True, text=True)
    if p.stdout:
        sys.stdout.write(p.stdout)
    if p.stderr:
        sys.stderr.write(p.stderr)
    return p.returncode


def _create_args(tr: str) -> list[str]:
    # No /RL to avoid 'HIGHEST' incompat errors; rely on default runlevel.
    # Schedule: Weekly (Mon–Fri), start 09:00, repeat every 5 min, duration 8h, interactive.
    return [
        "schtasks",
        "/Create",
        "/TN",
        TASK,
        "/TR",
        tr,
        "/SC",
        "WEEKLY",
        "/D",
        "MON,TUE,WED,THU,FRI",
        "/ST",
        "09:00",
        "/RI",
        "5",
        "/DU",
        "08:00",
        "/IT",
        "/F",
    ]


def create_task() -> int:
    tr = f"{shortpath(PY)} {shortpath(RUN)}"
    return _exec(_create_args(tr))


def delete_task() -> int:
    return _exec(["schtasks", "/Delete", "/TN", TASK, "/F"])


def run_now() -> int:
    return _exec(["schtasks", "/Run", "/TN", TASK])


def query() -> int:
    return _exec(["schtasks", "/Query", "/TN", TASK, "/V", "/FO", "LIST"])


def run_wait(timeout_s: int = 15) -> int:
    before = LOGF.stat().st_mtime if LOGF.exists() else 0.0
    rc = run_now()
    if rc != 0:
        return rc
    deadline = time.time() + max(1, timeout_s)
    while time.time() < deadline:
        if LOGF.exists() and LOGF.stat().st_mtime > before:
            print(f"\n[ok] log updated: {LOGF}")
            try:
                print(LOGF.read_text(encoding="utf-8").splitlines()[-20:])
            except Exception:
                pass
            return 0
        time.sleep(0.5)
    print("\n[warn] log not updated within timeout")
    return 0  # task may still run; we just didn’t observe write yet


def main(argv: list[str]) -> int:
    if not PY.exists():
        print(f"Missing venv python: {PY}", file=sys.stderr)
        return 2
    if not RUN.exists():
        print(f"Missing runner: {RUN}", file=sys.stderr)
        return 2
    if len(argv) < 2:
        print(
            "Usage: install_scheduler.py [create|recreate|delete|run|run_wait|query]",
            file=sys.stderr,
        )
        return 1
    op = argv[1].lower()
    if op == "create":
        return create_task()
    if op == "recreate":
        delete_task()
        return create_task()
    if op == "delete":
        return delete_task()
    if op == "run":
        return run_now()
    if op == "run_wait":
        return run_wait(int(argv[2]) if len(argv) > 2 else 15)
    if op == "query":
        return query()
    print(f"Unknown op: {op}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
