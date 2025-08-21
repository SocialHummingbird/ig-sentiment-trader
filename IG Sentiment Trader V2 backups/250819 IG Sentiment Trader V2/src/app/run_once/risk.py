from __future__ import annotations

from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime, timezone
import csv
import tomllib

TRADE_LOG = Path("data") / "logs" / "trade_log.csv"


def _load_toml(path: str) -> dict:
    p = Path(path)
    if not path or not p.exists():
        return {}
    with p.open("rb") as fh:
        return tomllib.load(fh)


def _parse_bool(val: str) -> bool:
    v = str(val).strip().lower()
    return v in {"1", "true", "t", "yes", "y"}


def _parse_ts(ts_raw: str) -> Optional[datetime]:
    """
    Parse ISO-like timestamps robustly:
    - Accepts 'Z' timezone suffix (converted to +00:00)
    - Returns timezone-aware UTC datetime if possible; None on failure
    """
    if not ts_raw:
        return None
    s = ts_raw.strip()
    # Normalize Zulu suffix
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except Exception:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _read_trades_today(*, include_dry_run: bool, now_utc: Optional[datetime] = None) -> int:
    """
    Count today's trades from data/logs/trade_log.csv.
    CSV header (per trade_log.py):
      timestamp,epic,direction,size,reason,dry_run
    """
    now_utc = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    today_date = now_utc.date()

    if not TRADE_LOG.exists():
        return 0

    cnt = 0
    # utf-8-sig guards against BOMs creeping in
    with TRADE_LOG.open("r", newline="", encoding="utf-8-sig") as f:
        rdr = csv.DictReader(f)
        for row in rdr:
            ts = _parse_ts(row.get("timestamp", ""))
            if ts is None or ts.date() != today_date:
                continue
            if include_dry_run:
                cnt += 1
            else:
                if not _parse_bool(row.get("dry_run", "false")):
                    cnt += 1
    return cnt


def check_all(config_path: Optional[str], *, now_utc: Optional[datetime] = None):
    """
    No-network risk checks via TOML.

    [risk]
    max_concurrent_positions = 0|1|2|...   # <=0 → block (placeholder; no position data)
    max_trades_per_run       = 0|1|2|...   # <=0 → block (placeholder; per-process counter external)
    daily_loss_limit_gbp     = 0|10|...    # <=0 → block (placeholder; no P/L in logs)
    max_trades_per_day       = 0|1|2|...   # log-aware (counts today's trades)
    cooldown_minutes         = 0|5|10|...  # global cooldown since last trade (any epic)
    include_dry_run_in_counts = true|false # default false

    Returns:
      - dict {"which": "...", "reason": "...", "metrics": {...}} when blocked
      - False when allowed
    """
    if not config_path:
        return False

    data = _load_toml(config_path)
    risk_cfg: Dict[str, Any] = data.get("risk", {})

    # Preserve existing semantics for these three:
    mc = risk_cfg.get("max_concurrent_positions")
    if mc is not None and mc <= 0:
        return {
            "which": "concurrent",
            "reason": "max_concurrent_positions reached or configured as 0",
            "metrics": {"configured": mc},
        }

    mt = risk_cfg.get("max_trades_per_run")
    if mt is not None and mt <= 0:
        return {
            "which": "max_trades",
            "reason": "max_trades_per_run reached or configured as 0",
            "metrics": {"configured": mt},
        }

    dl = risk_cfg.get("daily_loss_limit_gbp")
    if dl is not None and dl <= 0:
        return {
            "which": "daily_loss",
            "reason": "daily_loss_limit_gbp reached or configured as 0 (no P/L available)",
            "metrics": {"configured": dl},
        }

    include_dry = bool(risk_cfg.get("include_dry_run_in_counts", False))

    # Max trades per day (UTC)
    mtd = risk_cfg.get("max_trades_per_day")
    if mtd is not None:
        trades_today = _read_trades_today(include_dry_run=include_dry, now_utc=now_utc)
        if mtd <= 0 or trades_today >= int(mtd):
            return {
                "which": "max_trades_per_day",
                "reason": f"trades today {trades_today} reached limit {mtd}",
                "metrics": {"trades_today": trades_today, "limit": int(mtd), "include_dry_run": include_dry},
            }

    # Global cooldown since last trade (any epic)
    cd_min = risk_cfg.get("cooldown_minutes")
    if cd_min is not None:
        last_ts = None
        if TRADE_LOG.exists():
            with TRADE_LOG.open("r", newline="", encoding="utf-8-sig") as f:
                rdr = csv.DictReader(f)
                for row in rdr:
                    ts = _parse_ts(row.get("timestamp", ""))
                    if ts is None:
                        continue
                    if not include_dry and _parse_bool(row.get("dry_run", "false")):
                        continue
                    if (last_ts is None) or (ts > last_ts):
                        last_ts = ts

        if last_ts is not None:
            now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
            elapsed_min = (now - last_ts).total_seconds() / 60.0
            if cd_min <= 0 or elapsed_min < float(cd_min):
                wait_more = max(0.0, float(cd_min) - elapsed_min)
                return {
                    "which": "cooldown",
                    "reason": f"cooldown active: last trade {elapsed_min:.1f} min ago; need {cd_min} min",
                    "metrics": {
                        "elapsed_minutes": round(elapsed_min, 3),
                        "required_minutes": float(cd_min),
                        "wait_more": round(wait_more, 3),
                    },
                }

    return False
