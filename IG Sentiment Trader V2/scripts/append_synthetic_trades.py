#!/usr/bin/env python3
from __future__ import annotations

import csv
from pathlib import Path
from datetime import datetime, timezone, timedelta

# Canonical trades.csv schema (7 columns)
FIELDS = ["timestamp", "epic", "decision", "final_decision", "score", "size", "dry"]


def _ensure_header(p: Path) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists() or p.read_text(encoding="utf-8").strip() == "":
        with p.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerow(FIELDS)


def _append(p: Path, rows: list[dict]) -> None:
    _ensure_header(p)
    with p.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        for r in rows:
            w.writerow(r)


def main() -> int:
    base = datetime.now(timezone.utc)

    def ts(off_min: int) -> str:
        return (base + timedelta(minutes=off_min)).isoformat().replace("+00:00", "Z")

    rows = [
        {
            "timestamp": ts(0),
            "epic": "TEST.EPIC",
            "decision": "buy",
            "final_decision": "BUY",
            "score": 0.8,
            "size": 1,
            "dry": False,
        },
        {
            "timestamp": ts(5),
            "epic": "TEST.EPIC",
            "decision": "hold",
            "final_decision": "NO_TRADE",
            "score": 0.0,
            "size": 0,
            "dry": False,
        },
        {
            "timestamp": ts(10),
            "epic": "TEST.EPIC",
            "decision": "sell",
            "final_decision": "SELL",
            "score": -0.7,
            "size": 1,
            "dry": False,
        },
    ]

    out = Path("data") / "logs" / "trades.csv"
    _append(out, rows)
    print(f"Appended {len(rows)} rows to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
