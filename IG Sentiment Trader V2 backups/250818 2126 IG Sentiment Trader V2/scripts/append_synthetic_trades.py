from __future__ import annotations
import csv, datetime as dt
from pathlib import Path

# Must match the repair tool’s header
FIELDS = [
    "timestamp",
    "epic",
    "decision",
    "raw_decision",
    "final_decision",
    "score",
    "risk.ok",
    "risk.reason",
]

def ensure_header(csv_path: Path) -> None:
    if not csv_path.exists() or csv_path.read_text(encoding="utf-8").strip() == "":
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        with csv_path.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(FIELDS)

def append_rows(csv_path: Path, rows: list[dict]) -> None:
    ensure_header(csv_path)
    with csv_path.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        for r in rows:
            w.writerow(r)

def main() -> int:
    now = dt.datetime.now()
    t = lambda m: (now + dt.timedelta(minutes=m)).strftime("%Y-%m-%d %H:%M:%S")

    rows = [
        {
            "timestamp": t(0),
            "epic": "TEST.EPIC",
            "decision": "buy",
            "raw_decision": "BUY",
            "final_decision": "BUY",
            "score": "0.80",
            "risk.ok": "true",
            "risk.reason": "",
        },
        {
            "timestamp": t(5),
            "epic": "TEST.EPIC",
            "decision": "hold",
            "raw_decision": "NO_TRADE",
            "final_decision": "NO_TRADE",
            "score": "0.00",
            "risk.ok": "true",
            "risk.reason": "",
        },
        {
            "timestamp": t(10),
            "epic": "TEST.EPIC",
            "decision": "sell",
            "raw_decision": "SELL",
            "final_decision": "SELL",
            "score": "-0.70",
            "risk.ok": "true",
            "risk.reason": "",
        },
    ]

    csv_path = Path("data/logs/trade_log.csv")
    append_rows(csv_path, rows)
    print(f"Appended {len(rows)} rows to {csv_path}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
