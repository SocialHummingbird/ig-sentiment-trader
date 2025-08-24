"""
Core logic for a single run of the sentiment trader.

No-network core: compute decision from sentiment/thresholds,
optionally write a CSV row, and return a JSON-ready dict.

Enhancements:
- Back-compat: lower-case "decision", thresholds, CSV logging.
- Add "raw_decision" (upper), "final_decision" (upper), top-level "score".
- Risk guard (final_decision may be NO_TRADE).
- Market-hours guard via config (final_decision may be NO_TRADE).
- In --dry mode: skip market-hours gating (tests/demos must run).
- Always return logs.dir (defaults to "data/logs" when none provided).
- trades.csv schema: timestamp,epic,decision,final_decision,score,size,dry
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Tuple, Optional
from datetime import datetime, timezone

# Import config-based risk checks (gracefully degrade if unavailable)
try:
    from ..run_once.risk import check_all as risk_check_all  # type: ignore
except Exception:  # pragma: no cover

    def risk_check_all(_: Optional[str]):  # type: ignore
        return False


# Import trading-hours gate (gracefully degrade if unavailable)
try:
    from .gates import trading_window_allows  # type: ignore
    from .config import AppConfig  # type: ignore
except Exception:  # pragma: no cover
    trading_window_allows = None  # type: ignore
    AppConfig = None  # type: ignore


def _gate(score: float, buy_thr: float, sell_thr: float) -> Tuple[str, str]:
    if score >= buy_thr:
        return "buy", "BUY"
    if score <= sell_thr:
        return "sell", "SELL"
    return "hold", "NO_TRADE"


def run_once_logic(
    epic: str,
    lookback: int,
    buy_thr: float,
    sell_thr: float,
    size: float,
    dry: bool,
    sentiment: Dict[str, Any],
    log_dir: str | None = None,
    config_path: Optional[str] = None,
    now_utc: Optional[datetime] = None,
) -> Dict[str, Any]:
    # Robust numeric extraction
    raw_score = sentiment.get("score", 0.0)
    try:
        score = float(raw_score)
    except Exception:
        score = 0.0

    decision_lc, decision_uc = _gate(score, float(buy_thr), float(sell_thr))
    now_utc = now_utc or datetime.now(timezone.utc)

    # Ensure we always expose a logs dir for downstream writers (fills, etc.)
    effective_log_dir = log_dir or "data/logs"

    # ---------- RISK FIRST ----------
    risk_block = risk_check_all(config_path)
    if risk_block:
        final_uc = "NO_TRADE"
        risk_info: Dict[str, Any] = {
            "ok": False,
            "which": risk_block.get("which"),
            "reason": risk_block.get("reason"),
        }
        m = risk_block.get("metrics")
        if isinstance(m, dict):
            risk_info["metrics"] = m

        result: Dict[str, Any] = {
            "stage": "ok",
            "epic": epic,
            "lookback": int(lookback),
            "thresholds": {"buy": float(buy_thr), "sell": float(sell_thr)},
            "size": float(size),
            "dry": bool(dry),
            "decision": decision_lc,
            "raw_decision": decision_uc,
            "final_decision": final_uc,
            "score": score,
            "sentiment": sentiment,
            "risk": risk_info,
            "logs": {"dir": str(effective_log_dir)},
        }

        # Write trades.csv row if a dir is configured/available
        try:
            path = Path(effective_log_dir)
            path.mkdir(parents=True, exist_ok=True)
            trades_file = path / "trades.csv"
            header = "timestamp,epic,decision,final_decision,score,size,dry\n"
            row = f"{now_utc.isoformat()},{epic},{decision_lc},{final_uc},{score},{float(size)},{bool(dry)}\n"
            if not trades_file.exists():
                trades_file.write_text(header, encoding="utf-8")
            with trades_file.open("a", encoding="utf-8") as f:
                f.write(row)
        except Exception:
            pass

        return result
    # --------------------------------

    # Market-hours gate (only if risk passed)
    time_blocked = False
    unmapped_block = False

    # In DRY mode we bypass time-window gating so tests/demos always proceed.
    if not dry and (config_path and trading_window_allows and AppConfig):
        try:
            cfg = AppConfig(Path(config_path))  # type: ignore

            # Optional: detect unmapped symbol if config enforces blocking
            try:
                from .time_windows import resolve_market_for_symbol  # type: ignore

                mk = resolve_market_for_symbol(epic or "", cfg.symbols, default=None)
                if mk is None and getattr(cfg.guards, "block_unmapped_symbols", False):
                    unmapped_block = True
            except Exception:
                # If resolution fails, continue; reason will fall back
                pass

            ok = trading_window_allows(epic, cfg, now_utc=now_utc)  # type: ignore
            if not ok:
                time_blocked = True
        except Exception:
            # Fail-open if config parse/gate fails
            time_blocked = False

    final_uc = decision_uc
    risk_info: Dict[str, Any] = {"ok": True, "which": None, "reason": "ok"}

    if time_blocked:
        final_uc = "NO_TRADE"
        reason = "unmapped_symbol" if unmapped_block else "time_window_block"
        risk_info = {"ok": False, "which": "time_window", "reason": reason}

    result: Dict[str, Any] = {
        "stage": "ok",
        "epic": epic,
        "lookback": int(lookback),
        "thresholds": {"buy": float(buy_thr), "sell": float(sell_thr)},
        "size": float(size),
        "dry": bool(dry),
        "decision": decision_lc,
        "raw_decision": decision_uc,
        "final_decision": final_uc,
        "score": score,
        "sentiment": sentiment,
        "risk": risk_info,
        "logs": {"dir": str(effective_log_dir)},
    }

    # Write trades.csv row
    try:
        path = Path(effective_log_dir)
        path.mkdir(parents=True, exist_ok=True)
        trades_file = path / "trades.csv"
        header = "timestamp,epic,decision,final_decision,score,size,dry\n"
        row = f"{now_utc.isoformat()},{epic},{decision_lc},{final_uc},{score},{float(size)},{bool(dry)}\n"
        if not trades_file.exists():
            trades_file.write_text(header, encoding="utf-8")
        with trades_file.open("a", encoding="utf-8") as f:
            f.write(row)
    except Exception:
        pass

    return result
