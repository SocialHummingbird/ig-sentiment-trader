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


def _utc_today_bounds(now_utc: datetime):
    start = now_utc.replace(hour=0, minute=0, second=0, microsecond=0)
    return start, start.replace(day=start.day)  # same day; end exclusive not needed for equality check


def _parse_bool(val: str) -> bool:
    v = str(val).strip().lower()
    return v in {"1", "true", "t", "yes", "y"}


def _row_is_dry(row: dict) -> bool:
    """
    Returns True if the trade row is a dry run. Supports both 'dry' (canonical)
    and 'dry_run' (legacy). Missing/empty → False.
    """
    if "dry" in row:
        return _parse_bool(row.get("dry", "false"))
    if "dry_run" in row:
        return _parse_bool(row.get("dry_run", "false"))
    return False


def _read_trades_today(*, include_dry_run: bool, now_utc: Optional[datetime] = None) -> int:
    """
    Counts today's trades from data/logs/trade_log.csv.

    Canonical CSV header (since 2025-08-20):
      ["timestamp","epic","decision","final_decision","score","size","dry",
       "risk_ok","risk_which","risk_reason","risk_metrics"]

    Backwards compatibility: if an older file uses "dry_run", we treat it as "dry".
    """
    now_utc = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if not TRADE_LOG.exists():
        return 0

    today_date = now_utc.date()
    count = 0
    with TRADE_LOG.open("r", newline="") as f:
        rdr = csv.DictReader(f)
        for row in rdr:
            ts_raw = row.get("timestamp", "")
            try:
                # trade_log.py writes ISO timestamps; treat naive as UTC
                ts = datetime.fromisoformat(ts_raw)
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
            except Exception:
                continue
            if ts.date() != today_date:
                continue

            if include_dry_run:
                count += 1
            else:
                if not _row_is_dry(row):
                    count += 1
    return count


def check_all(config_path: Optional[str]):
    """
    Lightweight, no-network risk checks driven by a TOML file.

    Expected (optional) structure:

    [risk]
    max_concurrent_positions   = 0|1|2|...   # <=0 → block (placeholder, preserved)
    max_trades_per_run         = 0|1|2|...   # <=0 → block (placeholder, preserved)
    daily_loss_limit_gbp       = 0|10|...    # <=0 → block (placeholder, no P/L in logs)
    max_trades_per_day         = 0|1|2|...   # NEW: log-aware (counts today's trades)
    cooldown_minutes           = 0|5|10|...  # NEW: global cooldown since last trade (any epic)
    include_dry_run_in_counts  = true|false  # default false (dry runs ignored in counts)

    Returns:
      - dict like {"which": "...", "reason": "...", "metrics": {...}} when blocked
      - False when not blocked
    """
    if not config_path:
        return False

    data = _load_toml(config_path)
    risk_cfg: Dict[str, Any] = data.get("risk", {})

    # Original placeholder guards (preserved behavior)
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
        # No realized P/L column available; keep placeholder semantics.
        return {
            "which": "daily_loss",
            "reason": "daily_loss_limit_gbp reached or configured as 0 (no P/L available to compute)",
            "metrics": {"configured": dl},
        }

    # ------- NEW: log-aware guards -------
    include_dry = bool(risk_cfg.get("include_dry_run_in_counts", False))

    # 1) Max trades per day (UTC)
    mtd = risk_cfg.get("max_trades_per_day")
    if mtd is not None:
        trades_today = _read_trades_today(include_dry_run=include_dry)
        if mtd <= 0 or trades_today >= int(mtd):
            return {
                "which": "max_trades_per_day",
                "reason": f"trades today {trades_today} reached limit {mtd}",
                "metrics": {"trades_today": trades_today, "limit": int(mtd), "include_dry_run": include_dry},
            }

    # 2) Global cooldown since last trade (any epic)
    cd_min = risk_cfg.get("cooldown_minutes")
    if cd_min is not None:
        # Find most recent trade timestamp
        last_ts = None
        if TRADE_LOG.exists():
            with TRADE_LOG.open("r", newline="") as f:
                rdr = csv.DictReader(f)
                for row in rdr:
                    ts_raw = row.get("timestamp", "")
                    try:
                        ts = datetime.fromisoformat(ts_raw)
                        if ts.tzinfo is None:
                            ts = ts.replace(tzinfo=timezone.utc)
                    except Exception:
                        continue
                    # If excluding dry runs, skip them
                    if not include_dry and _row_is_dry(row):
                        continue
                    if (last_ts is None) or (ts > last_ts):
                        last_ts = ts

        if last_ts is not None:
            now_utc = datetime.now(timezone.utc)
            elapsed_min = (now_utc - last_ts).total_seconds() / 60.0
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

    # Allowed
    return False
