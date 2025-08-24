# NOTE:
# trades.csv is intentionally LEAN and STABLE: exactly 7 columns
#   ["timestamp","epic","decision","final_decision","score","size","dry"]
# Risk metadata (ok/which/reason/metrics) is returned in the JSON result ONLY,
# not persisted to trades.csv. Keep header assertions aligned to this schema.


from __future__ import annotations
import csv

import src.app.core.run_once as run_once_mod
from src.app.core.run_once import run_once_logic


def test_run_once_logs_no_trade_when_risk_block(tmp_path, monkeypatch):
    log_dir = tmp_path / "logs"

    # Force a BUY gate, but block via risk
    monkeypatch.setattr(
        run_once_mod,
        "risk_check_all",
        lambda _: {"which": "test_guard", "reason": "blocked for test", "metrics": {"k": 1}},
        raising=True,
    )

    result = run_once_logic(
        epic="TEST.EPIC",
        lookback=3,
        buy_thr=0.1,
        sell_thr=-0.1,
        size=1.0,
        dry=False,
        sentiment={"score": 0.2},  # would be BUY without risk
        log_dir=str(log_dir),
        config_path="dummy.toml",
    )

    trades_file = log_dir / "trades.csv"
    assert trades_file.exists()

    with trades_file.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    assert len(rows) == 1
    row = rows[0]

    # Ungated decision vs final (risk-blocked)
    assert row["decision"] == "buy"
    assert row["final_decision"] == "NO_TRADE"
    assert result["raw_decision"] == "BUY"
    assert result["final_decision"] == "NO_TRADE"

    # Risk structure present
    assert result["risk"]["ok"] is False
    assert result["risk"]["which"] == "test_guard"
    assert result["risk"]["reason"] == "blocked for test"
    assert "metrics" in result["risk"]


def test_run_once_logging_appends_without_duplicate_header(tmp_path):
    log_dir = tmp_path / "logs"

    # 1st run
    run_once_logic(
        epic="TEST.EPIC.A",
        lookback=3,
        buy_thr=0.1,
        sell_thr=-0.1,
        size=1.0,
        dry=True,
        sentiment={"score": 0.2},
        log_dir=str(log_dir),
        config_path=None,
    )
    # 2nd run (different epic to distinguish rows)
    run_once_logic(
        epic="TEST.EPIC.B",
        lookback=3,
        buy_thr=0.1,
        sell_thr=-0.1,
        size=2.0,
        dry=False,
        sentiment={"score": -0.2},
        log_dir=str(log_dir),
        config_path=None,
    )

    trades_file = log_dir / "trades.csv"
    text = trades_file.read_text(encoding="utf-8")
    # Header line occurs exactly once
    assert text.count("timestamp,epic,decision,final_decision,score,size,dry") == 1

    with trades_file.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    assert len(rows) == 2
    epics = {r["epic"] for r in rows}
    assert {"TEST.EPIC.A", "TEST.EPIC.B"} <= epics
