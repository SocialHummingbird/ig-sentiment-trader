# NOTE:
# risk.check_all reads data/logs/trade_log.csv by default but tests point TRADE_LOG to a temp file.
# Timestamp parsing is tolerant:
#   - Full ISO with/without tzinfo, and simple 'YYYY-MM-DDTHH:MM:SS'.
#   - For daily counts, a 'YYYY-MM-DD' DATE PREFIX match is sufficient.
# Legacy headers are supported:
#   - 'direction,size,dry_run' => dry_run treated like canonical 'dry'.
# Dry-run counting is controlled by include_dry_run_in_counts (default False).


from pathlib import Path
from datetime import datetime, timedelta, timezone
from src.app.run_once import risk


def test_block_max_trades_per_day(tmp_path: Path):
    # make dummy trade log with 3 rows today
    log = tmp_path / "logs" / "trade_log.csv"
    log.parent.mkdir(parents=True, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")
    with log.open("w", encoding="utf-8") as f:
        f.write("timestamp,epic,direction,size,reason,dry_run\n")
        for i in range(3):
            f.write(f"{today}T12:0{i}:00,TEST,BUY,1.0,ok,false\n")

    cfg = tmp_path / "c.toml"
    cfg.write_text("[risk]\nmax_trades_per_day=2\n", encoding="utf-8")

    # patch TRADE_LOG to point at tmp log
    risk.TRADE_LOG = log

    out = risk.check_all(str(cfg))
    assert out and out["which"] == "max_trades_per_day"
    assert out["metrics"]["trades_today"] == 3


def test_cooldown_blocks_when_recent_trade(tmp_path: Path):
    log = tmp_path / "logs" / "trade_log.csv"
    log.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    recent = (now - timedelta(minutes=2)).replace(tzinfo=None).isoformat()
    log.write_text(
        "timestamp,epic,direction,size,reason,dry_run\n" f"{recent},TEST,SELL,1.0,ok,false\n",
        encoding="utf-8",
    )

    cfg = tmp_path / "c.toml"
    cfg.write_text("[risk]\ncooldown_minutes=5\n", encoding="utf-8")

    risk.TRADE_LOG = log
    out = risk.check_all(str(cfg))
    assert out and out["which"] == "cooldown"
    assert out["metrics"]["required_minutes"] == 5.0


def test_dry_runs_ignored_by_default_in_counts(tmp_path: Path):
    log = tmp_path / "logs" / "trade_log.csv"
    log.parent.mkdir(parents=True, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")
    log.write_text(
        "timestamp,epic,direction,size,reason,dry_run\n"
        f"{today}T08:00:00,TEST,BUY,1.0,ok,true\n"
        f"{today}T09:00:00,TEST,BUY,1.0,ok,true\n",
        encoding="utf-8",
    )

    cfg = tmp_path / "c.toml"
    cfg.write_text("[risk]\nmax_trades_per_day=1\n", encoding="utf-8")

    risk.TRADE_LOG = log
    out = risk.check_all(str(cfg))
    assert out is False  # dry runs ignored by default


def test_dry_runs_included_when_flag_set(tmp_path: Path):
    log = tmp_path / "logs" / "trade_log.csv"
    log.parent.mkdir(parents=True, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")
    log.write_text(
        "timestamp,epic,direction,size,reason,dry_run\n"
        f"{today}T08:00:00,TEST,BUY,1.0,ok,true\n"
        f"{today}T09:00:00,TEST,BUY,1.0,ok,true\n",
        encoding="utf-8",
    )

    cfg = tmp_path / "c.toml"
    cfg.write_text(
        "[risk]\nmax_trades_per_day=1\ninclude_dry_run_in_counts=true\n",
        encoding="utf-8",
    )

    risk.TRADE_LOG = log
    out = risk.check_all(str(cfg))
    assert out and out["which"] == "max_trades_per_day"
