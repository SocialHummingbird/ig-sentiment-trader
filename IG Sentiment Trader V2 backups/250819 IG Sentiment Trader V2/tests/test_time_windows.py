from datetime import datetime, timezone
from src.app.core.config import AppConfig
from src.app.core.gates import trading_window_allows
from pathlib import Path
import tomllib

def _cfg(tmp_path, body: str) -> AppConfig:
    p = tmp_path / "app.toml"
    p.write_text(body, encoding="utf-8")
    return AppConfig(p)

BASE = """
[risk]
max_trades_per_day = 5
cooldown_minutes = 5
include_dry_run_in_counts = true

[trading]
timezone = "Europe/London"
window_local = "08:00-21:00"
enforce_window = true

[markets.NASDAQ]
tz = "America/New_York"
window = "09:30-16:00"
days = ["Mon","Tue","Wed","Thu","Fri"]

[symbols.TSLA]
market = "NASDAQ"

[guards]
require_both_windows_ok = true
block_unmapped_symbols = true
"""

def test_uk_open_us_closed(tmp_path):
    cfg = _cfg(tmp_path, BASE)
    # 07:00 London (before local window) on a Monday
    now = datetime(2025, 1, 6, 7, 0, tzinfo=timezone.utc)  # adjust if needed
    assert trading_window_allows("TSLA", cfg, now_utc=now) is False

def test_us_regular_session_ok(tmp_path):
    cfg = _cfg(tmp_path, BASE)
    # 15:00 UTC ~ 10:00 NY (during US session), also within UK local window
    now = datetime(2025, 1, 6, 15, 0, tzinfo=timezone.utc)
    assert trading_window_allows("TSLA", cfg, now_utc=now) is True

def test_dst_mismatch_spring(tmp_path):
    cfg = _cfg(tmp_path, BASE)
    # Week when US is on DST and UK is not (mid‑March typical)
    # Pick 14:30 UTC -> 10:30 NY, Mon
    now = datetime(2025, 3, 17, 14, 30, tzinfo=timezone.utc)
    assert trading_window_allows("TSLA", cfg, now_utc=now) is True
