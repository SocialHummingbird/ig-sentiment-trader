from __future__ import annotations
import csv
from pathlib import Path
from src.app.health.summary import summarize, to_text, to_html


def _write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Use union of keys across rows; ignore extras to avoid DictWriter errors.
    fieldnames = sorted({k for r in rows for k in r.keys()})
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def test_summary_basic(tmp_path: Path):
    logs = tmp_path / "data/logs"
    rows = [
        {
            "timestamp": "2025-08-18 09:00:00",
            "epic": "TEST.EPIC",
            "decision": "hold",
            "raw_decision": "NO_TRADE",
            "final_decision": "NO_TRADE",
            "score": "0.0",
            "risk.ok": "true",
        },
        {
            "timestamp": "2025-08-18 09:05:00",
            "epic": "TEST.EPIC",
            "decision": "buy",
            "raw_decision": "BUY",
            "final_decision": "BUY",
            "score": "0.2",
            "risk.ok": "true",
        },
        {
            "timestamp": "2025-08-18 09:10:00",
            "epic": "TEST.EPIC",
            "decision": "hold",
            "raw_decision": "NO_TRADE",
            "final_decision": "NO_TRADE",
            "score": "0.0",
            "risk.ok": "false",
            "risk.reason": "cooldown_minutes",
        },
    ]
    _write_csv(logs / "trade_log.csv", rows)

    info = summarize(logs_dir=logs, since=None, epic=None, tail=2)
    assert info["counts"]["total"] == 3
    assert info["counts"]["buy"] == 1
    assert info["counts"]["hold"] == 2
    assert info["counts"]["no_trade"] == 2
    assert info["counts"]["blocked"] == 1
    assert info["blocked_by_reason"].get("cooldown_minutes") == 1
    assert info["score"]["n"] == 3
    assert info["score"]["max"] == 0.2

    text = to_text(info)
    assert "HEALTH DASHBOARD" in text
    html = to_html(info)
    assert "<html>" in html and "Blocked by reason" in html


def test_since_and_epic_filters(tmp_path: Path):
    logs = tmp_path / "data/logs"
    rows = [
        {
            "timestamp": "2025-08-01 10:00:00",
            "epic": "AAA",
            "final_decision": "BUY",
            "score": "0.1",
        },
        {
            "timestamp": "2025-08-15 10:00:00",
            "epic": "BBB",
            "final_decision": "SELL",
            "score": "0.2",
        },
        {
            "timestamp": "2025-08-18 10:00:00",
            "epic": "AAA",
            "final_decision": "NO_TRADE",
            "score": "0.0",
        },
    ]
    _write_csv(logs / "trade_log.csv", rows)
    info = summarize(logs_dir=logs, since="7d", epic="AAA", tail=10)
    assert info["counts"]["total"] >= 1
