"""
Core logic for a single run of the sentiment trader.

This remains a no-network core: compute decision from sentiment/thresholds,
optionally write a CSV row, and return a JSON-ready dict.

Enhancements:
- Preserve backward compatibility (lower-case "decision", thresholds, CSV logging).
- Add "raw_decision" (upper), "final_decision" (upper), and top-level "score".
- Risk guard integrated (final_decision may be NO_TRADE).
- Market-hours guard via config (final_decision may be NO_TRADE).
- trades.csv now includes timestamp + final_decision.
- risk info returns structured fields: {"ok", "which", "reason", "metrics"}.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Tuple, Optional
from datetime import datetime, timezone

# Import config-based risk checks (gracefully degrade if unavailable)
try:
    from ..run_once.risk import check_all as risk_check_all  # type: ignore
except Exception:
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
    """
    Map score to a decision. Returns (lower_case, UPPER_CASE canonical).
    lower_case preserves backward compatibility with existing consumers.
    """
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
    # Optional config path for risk checks (non-breaking default)
    config_path: Optional[str] = None,
    # Optional clock injection for tests
    now_utc: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Core execution of a single run.
    """
    # Robust numeric extraction
    raw_score = sentiment.get("score", 0.0)
    try:
        score = float(raw_score)
    except Exception:
        score = 0.0

    # Decision gating
    decision_lc, decision_uc = _gate(score, float(buy_thr), float(sell_thr))

    # Timestamp (UTC) for gating/tests
    now_utc = now_utc or datetime.now(timezone.utc)

    # ---------- RISK FIRST (short-circuit on block) ----------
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

        # Build result
        result: Dict[str, Any] = {
            "stage": "ok",
            "epic": epic,
            "lookback": int(lookback),
            "thresholds": {"buy": float(buy_thr), "sell": float(sell_thr)},
            "size": float(size),
            "dry": bool(dry),
            "decision": decision_lc,     # backwards-compatible
            "raw_decision": decision_uc, # "BUY" | "SELL" | "NO_TRADE"
            "final_decision": final_uc,  # actual action after risk
            "score": score,
            "sentiment": sentiment,
            "risk": risk_info,
        }

        # Optional CSV logging
        if log_dir:
            path = Path(log_dir)
            try:
                path.mkdir(parents=True, exist_ok=True)
                result["logs"] = {"dir": str(path)}

                trades_file = path / "trades.csv"
                header = "timestamp,epic,decision,final_decision,score,size,dry\n"
                timestamp = now_utc.isoformat()
                row = f"{timestamp},{epic},{decision_lc},{final_uc},{score},{float(size)},{bool(dry)}\n"
                if not trades_file.exists():
                    trades_file.write_text(header, encoding="utf-8")
                with trades_file.open("a", encoding="utf-8") as f:
                    f.write(row)
            except Exception:
                # Logging must never break the run
                pass

        return result
    # ---------------------------------------------------------

    # Market-hours gate (only if risk passed)
    time_blocked = False
    if config_path and trading_window_allows and AppConfig:
        try:
            cfg = AppConfig(Path(config_path))  # type: ignore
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
        risk_info = {"ok": False, "which": "time_window", "reason": "time_window_block"}

    # Result payload
    result: Dict[str, Any] = {
        "stage": "ok",
        "epic": epic,
        "lookback": int(lookback),
        "thresholds": {"buy": float(buy_thr), "sell": float(sell_thr)},
        "size": float(size),
        "dry": bool(dry),
        "decision": decision_lc,          # backwards-compatible
        "raw_decision": decision_uc,      # "BUY" | "SELL" | "NO_TRADE"
        "final_decision": final_uc,       # actual action after risk/time window
        "score": score,
        "sentiment": sentiment,
        "risk": risk_info,
    }

    # Optional CSV logging
    if log_dir:
        path = Path(log_dir)
        try:
            path.mkdir(parents=True, exist_ok=True)
            result["logs"] = {"dir": str(path)}

            trades_file = path / "trades.csv"
            header = "timestamp,epic,decision,final_decision,score,size,dry\n"
            timestamp = now_utc.isoformat()
            row = f"{timestamp},{epic},{decision_lc},{final_uc},{score},{float(size)},{bool(dry)}\n"
            if not trades_file.exists():
                trades_file.write_text(header, encoding="utf-8")
            with trades_file.open("a", encoding="utf-8") as f:
                f.write(row)
        except Exception:
            # Logging must never break the run
            pass

    return result
