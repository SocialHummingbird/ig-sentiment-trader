from __future__ import annotations

from pathlib import Path
from typing import Optional, Dict, Any, Tuple, Iterable
from datetime import datetime, timezone, timedelta
import csv

# tomllib available in 3.11+, optional otherwise
try:  # pragma: no cover
    import tomllib  # type: ignore
except Exception:  # pragma: no cover
    tomllib = None  # type: ignore

# Preserve legacy constant (tests monkeypatch this)
TRADE_LOG = Path("data") / "logs" / "trade_log.csv"

# Canonical + legacy file names under a logs dir
CANONICAL_TRADES = "trades.csv"
LEGACY_TRADE_LOG = "trade_log.csv"

# ----------------------------
# Config + coercion helpers
# ----------------------------


def _load_toml(path: Optional[str]) -> dict:
    if not path or not tomllib:
        return {}
    p = Path(path)
    if not p.exists():
        return {}
    with p.open("rb") as fh:
        return tomllib.load(fh) or {}


def _cfg_logs_dir(cfg: dict) -> Path:
    # Allow overriding logs dir via [logs].dir; default to data/logs
    logs = cfg.get("logs") or {}
    base = logs.get("dir") or "data/logs"
    try:
        return Path(str(base))
    except Exception:
        return Path("data") / "logs"


def _coerce_bool(val: Any, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    s = str(val).strip().lower()
    if s in {"1", "true", "t", "yes", "y", "on"}:
        return True
    if s in {"0", "false", "f", "no", "n", "off"}:
        return False
    return default


def _coerce_int(val: Any, default: Optional[int] = None) -> Optional[int]:
    try:
        if val is None or val == "":
            return default
        return int(val)
    except Exception:
        try:
            return int(float(val))
        except Exception:
            return default


def _coerce_float(val: Any, default: Optional[float] = None) -> Optional[float]:
    try:
        if val is None or val == "":
            return default
        return float(val)
    except Exception:
        return default


# ----------------------------
# CSV + parsing helpers
# ----------------------------


def _normalize_row_keys(rows: Iterable[Dict[str, Any]]) -> list[Dict[str, Any]]:
    """Strip a leading BOM from field names (e.g., '\ufefftimestamp' → 'timestamp')."""
    out: list[Dict[str, Any]] = []
    for r in rows:
        out.append({(k.lstrip("\ufeff") if isinstance(k, str) else k): v for k, v in r.items()})
    return out


def _open_csv_utf8sig(path: Path) -> Iterable[Dict[str, str]]:
    """
    Read CSV with UTF-8-SIG tolerance; hard-fallback to utf-8(errors='replace').
    Also normalizes header keys to drop any embedded BOM.
    Returns list of dict rows; [] when file missing/unreadable.
    """
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
            return _normalize_row_keys(rows)
    except Exception:
        try:
            with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
                rows = list(csv.DictReader(f))
                return _normalize_row_keys(rows)
        except Exception:
            return []


def _candidate_logs(logs_dir: Path) -> Tuple[Path, ...]:
    """
    Prefer canonical trades.csv, then legacy trade_log.csv within logs_dir.
    Also include the module-level TRADE_LOG path (tests monkeypatch this).
    """
    candidates = [logs_dir / CANONICAL_TRADES, logs_dir / LEGACY_TRADE_LOG]
    try:
        tl = TRADE_LOG if isinstance(TRADE_LOG, Path) else Path(str(TRADE_LOG))
    except Exception:
        tl = Path("data") / "logs" / "trade_log.csv"
    if tl not in candidates:
        candidates.append(tl)
    return tuple(candidates)


def _parse_ts(ts_raw: str | None) -> Optional[datetime]:
    """
    Tolerant timestamp parser:
    - ISO 8601 with/without timezone (naive → UTC)
    - Accept trailing 'Z'
    - Fallback to date-only handled by caller via prefix match
    """
    if not ts_raw:
        return None
    s = str(ts_raw).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
    except Exception:
        try:
            # legacy exact-second format
            dt = datetime.strptime(s, "%Y-%m-%dT%H:%M:%S")
        except Exception:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt


def _row_is_dry(row: dict) -> bool:
    """
    True if the row is a dry run. Supports 'dry' (canonical) and 'dry_run' (legacy).
    Missing/empty → False.
    """
    if "dry" in row:
        return _coerce_bool(row.get("dry"))
    if "dry_run" in row:
        return _coerce_bool(row.get("dry_run"))
    return False


def _final_decision(row: dict) -> Optional[str]:
    """
    Extract the action/outcome:
      - Canonical: final_decision
      - Legacy:    direction
    Returns uppercased string or None.
    """
    val = row.get("final_decision") or row.get("finalDecision") or row.get("direction")
    if val is None:
        return None
    out = str(val).strip().upper()
    return out or None


def _is_actionable(row: dict) -> bool:
    fd = _final_decision(row)
    return fd in {"BUY", "SELL"}


def _utc_today_bounds(now_utc: Optional[datetime] = None) -> Tuple[datetime, datetime, str]:
    now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    start = datetime(year=now.year, month=now.month, day=now.day, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    return start, end, start.date().isoformat()


def _scan_rows_today(
    rows: Iterable[dict],
    *,
    include_dry_run: bool,
    actionable_only: bool,
    now_utc: Optional[datetime] = None,
) -> Tuple[int, Optional[datetime]]:
    """
    Count rows for 'today' (UTC) and return (count, last_ts).
    Optionally filters actionable-only and/or non-dry rows.
    """
    start, end, prefix = _utc_today_bounds(now_utc)
    count = 0
    last_ts: Optional[datetime] = None
    for row in rows:
        ts_raw = (
            row.get("timestamp", "")
            or row.get("time", "")
            or row.get("ts", "")
            or row.get("datetime", "")
        )
        ts = _parse_ts(ts_raw)
        is_today = False
        if ts is not None:
            is_today = start <= ts < end
        else:
            # fallback: prefix compare YYYY-MM-DD
            if isinstance(ts_raw, str) and ts_raw.strip().startswith(prefix):
                is_today = True

        if not is_today:
            continue
        if actionable_only and not _is_actionable(row):
            continue
        if not include_dry_run and _row_is_dry(row):
            continue

        count += 1
        if ts is not None and (last_ts is None or ts > last_ts):
            last_ts = ts

    return count, last_ts


def _read_actionable_today(
    logs_dir: Path,
    *,
    include_dry_run: bool,
    now_utc: Optional[datetime] = None,
) -> Tuple[int, Optional[datetime]]:
    """
    Prefer canonical trades.csv; fallback to legacy trade_log.csv (within logs_dir)
    and finally the module-level TRADE_LOG. Returns (count_today, last_ts_today).
    """
    for path in _candidate_logs(logs_dir):
        rows = _open_csv_utf8sig(path)
        if not rows:
            continue
        count, last_ts = _scan_rows_today(
            rows, include_dry_run=include_dry_run, actionable_only=True, now_utc=now_utc
        )
        # Use the first file that yields any relevant data
        if count or last_ts:
            return count, last_ts
    return 0, None


# ----------------------------
# Public: check_all()
# ----------------------------


def check_all(config_path: Optional[str]):
    """
    Lightweight, no-network risk checks driven by a TOML file.

    Config keys (all optional):

      [risk]
      max_concurrent_positions   = 0|1|2|...  # 0 → block-all (compat)
      max_trades_per_run         = 0|1|2|...  # 0 → block-all (compat)
      daily_loss_limit_gbp       = 0|10|...   # 0 → block-all (compat)
      max_trades_per_day         = 0|1|2|...
      cooldown_minutes           = 0|5|10|...
      include_dry_run_in_counts  = true|false

      [logs]
      dir = "data/logs"  # optional override; defaults to data/logs

    Returns:
      - dict {"which","reason","metrics":{...}} when a guard blocks, OR
      - False when all risk checks pass.
    """
    if not config_path:
        return False

    cfg = _load_toml(config_path)
    risk_cfg: Dict[str, Any] = cfg.get("risk", {}) if isinstance(cfg, dict) else {}
    logs_dir = _cfg_logs_dir(cfg)

    # --- Block-all semantics preserved for <=0 values (compat) ---
    mc = _coerce_int(risk_cfg.get("max_concurrent_positions"))
    if mc is not None and mc <= 0:
        return {
            "which": "concurrent",
            "reason": "max_concurrent_positions=0",
            "metrics": {"configured": mc},
        }

    mt = _coerce_int(risk_cfg.get("max_trades_per_run"))
    if mt is not None and mt <= 0:
        return {
            "which": "max_trades",
            "reason": "max_trades_per_run=0",
            "metrics": {"configured": mt},
        }

    dl = _coerce_float(risk_cfg.get("daily_loss_limit_gbp"))
    if dl is not None and dl <= 0:
        return {
            "which": "daily_loss",
            "reason": "daily_loss_limit_gbp=0",
            "metrics": {"configured": dl, "detail": "no P/L available to compute"},
        }

    # ------- Log-aware guards (UTC 'today', actionable-only) -------
    include_dry = _coerce_bool(risk_cfg.get("include_dry_run_in_counts"), False)

    # 1) Max trades per day (actionable only)
    mtd = _coerce_int(risk_cfg.get("max_trades_per_day"))
    if mtd is not None:
        trades_today, last_ts = _read_actionable_today(logs_dir, include_dry_run=include_dry)
        if mtd <= 0 or trades_today >= int(mtd):
            return {
                "which": "max_trades_per_day",
                "reason": "max_trades_per_day",  # <-- canonical, as tests expect
                "metrics": {
                    "trades_today": trades_today,
                    "limit": int(mtd),
                    "include_dry_run": include_dry,
                    **({"last_actionable_utc": last_ts.isoformat()} if last_ts else {}),
                    "detail": f"trades_today={trades_today}, limit={int(mtd)}",
                },
            }

    # 2) Global cooldown since last actionable trade (any date)
    cd_min = _coerce_int(risk_cfg.get("cooldown_minutes"))
    if cd_min is not None and cd_min > 0:
        # First, try last actionable today
        _, last_today = _read_actionable_today(logs_dir, include_dry_run=include_dry)
        last_ts = last_today

        if last_ts is None:
            # Broaden search to find most recent actionable across candidates
            for path in _candidate_logs(logs_dir):
                rows = _open_csv_utf8sig(path)
                if not rows:
                    continue
                for row in rows:
                    if not _is_actionable(row):
                        continue
                    if not include_dry and _row_is_dry(row):
                        continue
                    ts = _parse_ts(
                        row.get("timestamp", "")
                        or row.get("time", "")
                        or row.get("ts", "")
                        or row.get("datetime", "")
                    )
                    if ts is None:
                        continue
                    if last_ts is None or ts > last_ts:
                        last_ts = ts
                if last_ts is not None:
                    break

        if last_ts is not None:
            now_utc = datetime.now(timezone.utc)
            elapsed_min = (now_utc - last_ts).total_seconds() / 60.0
            if elapsed_min < float(cd_min):
                wait_more = max(0.0, float(cd_min) - elapsed_min)
                return {
                    "which": "cooldown",
                    "reason": "cooldown",  # <-- canonical, as tests allow
                    "metrics": {
                        "elapsed_minutes": round(elapsed_min, 3),
                        "required_minutes": float(cd_min),
                        "wait_more": round(wait_more, 3),
                        "include_dry_run": include_dry,
                        **({"last_actionable_utc": last_ts.isoformat()} if last_ts else {}),
                        "detail": f"last={elapsed_min:.1f}m, need={cd_min}m",
                    },
                }

    # Allowed
    return False
