# NOTE:
# run_once writes a 7‑column trades.csv (no risk columns).
# This test asserts the canonical header and basic field integrity.
# If additional telemetry is needed, consume the JSON returned by run_once_logic
# rather than extending trades.csv (to keep the CSV backward compatible).


from __future__ import annotations
import csv
from pathlib import Path

from src.app.core.run_once import run_once_logic


def test_run_once_writes_timestamp_and_final_decision(tmp_path: Path):
    log_dir = tmp_path / "logs"

    result = run_once_logic(
        epic="TEST.EPIC",
        lookback=3,
        buy_thr=0.1,
        sell_thr=-0.1,
        size=1.0,
        dry=True,
        sentiment={"score": 0.2},
        log_dir=str(log_dir),
        config_path=None,
    )

    trades_file = log_dir / "trades.csv"
    assert trades_file.exists(), "trades.csv not created"

    with trades_file.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    # Header must match new schema
    assert reader.fieldnames == [
        "timestamp",
        "epic",
        "decision",
        "final_decision",
        "score",
        "size",
        "dry",
    ]

    assert len(rows) == 1
    row = rows[0]

    # Basic field checks
    assert "T" in row["timestamp"]  # ISO-ish
    assert row["epic"] == "TEST.EPIC"
    assert row["decision"] in ("buy", "sell", "hold")
    assert row["final_decision"] in ("BUY", "SELL", "NO_TRADE")

    # Numeric fields
    assert float(row["score"]) == 0.2
    assert float(row["size"]) == 1.0
    assert row["dry"] in ("True", "False")

    # Consistency with returned JSON
    assert row["final_decision"] == result["final_decision"]
    assert row["decision"] == result["decision"]
