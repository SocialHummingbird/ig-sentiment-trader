import json
import sys
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"


def run(cmd, cwd):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def test_append_synthetic_trades_writes_canonical_csv(tmp_path: Path):
    script = SCRIPTS_DIR / "append_synthetic_trades.py"
    rc, out, err = run([sys.executable, str(script)], tmp_path)
    assert rc == 0, err
    trades = tmp_path / "data" / "logs" / "trades.csv"
    assert trades.exists(), "trades.csv not created"
    lines = trades.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 4  # 1 header + 3 rows
    assert lines[0].split(",") == [
        "timestamp",
        "epic",
        "decision",
        "final_decision",
        "score",
        "size",
        "dry",
    ]


def test_confirm_and_enrich_fills_and_trades(tmp_path: Path):
    payload = {
        "epic": "TEST.EPIC",
        "decision": "BUY",
        "size": 1.0,
        "score": 0.8,
        "dry": True,
        "deal_reference": "DRY-UNIT-1",
        "reason": "unit-test",
    }
    jpath = tmp_path / "payload.json"
    jpath.write_text(json.dumps(payload), encoding="utf-8")

    script = SCRIPTS_DIR / "confirm_and_enrich.py"
    rc, out, err = run(
        [
            sys.executable,
            str(script),
            "--from-json",
            str(jpath),
            "--yes",
            "--write-trade",
        ],
        tmp_path,
    )
    assert rc == 0, err

    logs = tmp_path / "data" / "logs"
    trades = logs / "trades.csv"
    fills = logs / "trades_fills.csv"
    assert trades.exists(), "trades.csv not created"
    assert fills.exists(), "trades_fills.csv not created"

    t_head = trades.read_text(encoding="utf-8").splitlines()[0]
    f_head = fills.read_text(encoding="utf-8").splitlines()[0]
    assert t_head.split(",") == [
        "timestamp",
        "epic",
        "decision",
        "final_decision",
        "score",
        "size",
        "dry",
    ]
    assert f_head.split(",") == [
        "timestamp",
        "epic",
        "deal_reference",
        "status",
        "enriched",
        "reason",
    ]

    assert "BUY" in trades.read_text(encoding="utf-8")
    assert "DRY-UNIT-1" in fills.read_text(encoding="utf-8")


def test_confirm_and_enrich_noop_without_dealref_or_write_trade(tmp_path: Path):
    payload = {
        "epic": "TEST.EPIC",
        "decision": "SELL",
        "size": 1.0,
        "dry": True,
        # no "deal_reference"
    }
    jpath = tmp_path / "payload.json"
    jpath.write_text(json.dumps(payload), encoding="utf-8")

    script = SCRIPTS_DIR / "confirm_and_enrich.py"
    rc, out, err = run(
        [
            sys.executable,
            str(script),
            "--from-json",
            str(jpath),
            "--yes",
        ],
        tmp_path,
    )
    assert rc == 0, err

    logs = tmp_path / "data" / "logs"
    assert not (logs / "trades.csv").exists()
    assert not (logs / "trades_fills.csv").exists()
    assert "Nothing written" in out
