from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from src.app.core.run_once import run_once_logic


# ---------- Helpers ----------


def run_cli(args: list[str]) -> tuple[int, str, str]:
    """Run the CLI and return (rc, stdout, stderr)."""
    proc = subprocess.run(
        [sys.executable, "-m", "src.app.cli"] + args,
        capture_output=True,
        text=True,
    )
    return proc.returncode, proc.stdout, proc.stderr


# ---------- Unit-level tests (direct core.run_once) ----------


def test_unit_allows_when_not_configured(tmp_path: Path):
    """No config_path => no risk block; final == raw."""
    res = run_once_logic(
        epic="IX.D.SPTRD.IFS.IP",
        lookback=5,
        buy_thr=0.10,
        sell_thr=-0.10,
        size=1.0,
        dry=True,
        sentiment={"score": 0.90},  # BUY
        log_dir=None,
        config_path=None,
    )
    assert res["raw_decision"] == "BUY"
    assert res["final_decision"] == "BUY"
    assert isinstance(res.get("risk"), dict)
    assert res["risk"].get("ok") is True


def test_unit_blocks_max_trades(tmp_path: Path):
    """TOML risk: max_trades_per_run <= 0 should block."""
    cfg = tmp_path / "risk.toml"
    cfg.write_text("[risk]\nmax_trades_per_run = 0\n", encoding="utf-8")

    res = run_once_logic(
        epic="IX.D.SPTRD.IFS.IP",
        lookback=5,
        buy_thr=0.10,
        sell_thr=-0.10,
        size=1.0,
        dry=True,
        sentiment={"score": 0.90},  # would BUY
        log_dir=None,
        config_path=str(cfg),
    )
    assert res["raw_decision"] == "BUY"
    assert res["final_decision"] == "NO_TRADE"
    assert res["risk"].get("ok") is False
    assert "max_trades" in (res["risk"].get("reason") or "")


def test_unit_blocks_concurrent(tmp_path: Path):
    """TOML risk: max_concurrent_positions <= 0 should block."""
    cfg = tmp_path / "risk.toml"
    cfg.write_text("[risk]\nmax_concurrent_positions = 0\n", encoding="utf-8")

    res = run_once_logic(
        epic="IX.D.SPTRD.IFS.IP",
        lookback=5,
        buy_thr=0.10,
        sell_thr=-0.10,
        size=1.0,
        dry=True,
        sentiment={"score": 0.90},  # would BUY
        log_dir=None,
        config_path=str(cfg),
    )
    assert res["raw_decision"] == "BUY"
    assert res["final_decision"] == "NO_TRADE"
    assert res["risk"].get("ok") is False
    assert "concurrent" in (res["risk"].get("reason") or "")


def test_unit_blocks_daily_loss(tmp_path: Path):
    """TOML risk: daily_loss_limit_gbp <= 0 should block."""
    cfg = tmp_path / "risk.toml"
    cfg.write_text("[risk]\ndaily_loss_limit_gbp = 0\n", encoding="utf-8")

    res = run_once_logic(
        epic="IX.D.SPTRD.IFS.IP",
        lookback=5,
        buy_thr=0.10,
        sell_thr=-0.10,
        size=1.0,
        dry=True,
        sentiment={"score": 0.90},  # would BUY
        log_dir=None,
        config_path=str(cfg),
    )
    assert res["raw_decision"] == "BUY"
    assert res["final_decision"] == "NO_TRADE"
    assert res["risk"].get("ok") is False
    assert "daily_loss" in (res["risk"].get("reason") or "")


# ---------- CLI-level tests (subprocess) ----------


def test_cli_risk_block_concurrent(tmp_path: Path):
    cfg = tmp_path / "c.toml"
    cfg.write_text("[risk]\nmax_concurrent_positions=0\n", encoding="utf-8")

    rc, out, _ = run_cli(
        [
            "--config",
            str(cfg),
            "run-once",
            "--epic",
            "TEST",
            "--buy-thr",
            "0.1",
            "--sell-thr",
            "-0.1",
            "--score",
            "0.9",
            "--dry",
        ]
    )
    assert rc == 0  # stage 'ok' path
    data = json.loads(out)
    assert data["raw_decision"] == "BUY"
    assert data["final_decision"] == "NO_TRADE"
    assert data["risk"]["ok"] is False


def test_cli_risk_block_max_trades(tmp_path: Path):
    cfg = tmp_path / "c.toml"
    cfg.write_text("[risk]\nmax_trades_per_run=0\n", encoding="utf-8")

    rc, out, _ = run_cli(
        [
            "--config",
            str(cfg),
            "run-once",
            "--epic",
            "TEST",
            "--buy-thr",
            "0.1",
            "--sell-thr",
            "-0.1",
            "--score",
            "0.9",
            "--dry",
        ]
    )
    assert rc == 0
    data = json.loads(out)
    assert data["raw_decision"] == "BUY"
    assert data["final_decision"] == "NO_TRADE"
    assert data["risk"]["ok"] is False


def test_cli_risk_block_daily_loss(tmp_path: Path):
    cfg = tmp_path / "c.toml"
    cfg.write_text("[risk]\ndaily_loss_limit_gbp=0\n", encoding="utf-8")

    rc, out, _ = run_cli(
        [
            "--config",
            str(cfg),
            "run-once",
            "--epic",
            "TEST",
            "--buy-thr",
            "0.1",
            "--sell-thr",
            "-0.1",
            "--score",
            "0.9",
            "--dry",
        ]
    )
    assert rc == 0
    data = json.loads(out)
    assert data["raw_decision"] == "BUY"
    assert data["final_decision"] == "NO_TRADE"
    assert data["risk"]["ok"] is False


def test_cli_allows_when_not_configured():
    rc, out, _ = run_cli(
        [
            "run-once",
            "--epic",
            "TEST",
            "--buy-thr",
            "0.1",
            "--sell-thr",
            "-0.1",
            "--score",
            "0.9",
            "--dry",
        ]
    )
    assert rc == 0
    data = json.loads(out)
    assert data["raw_decision"] == "BUY"
    assert data["final_decision"] == "BUY"
    assert data["risk"]["ok"] is True
