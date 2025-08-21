"""
Core logic for a single run of the sentiment trader.

This remains a no-network core: compute decision from sentiment/thresholds,
optionally write a CSV row, and return a JSON-ready dict.

Non-breaking enhancements:
- Keep existing keys/behavior (lower-case "decision", "thresholds", CSV logging).
- Add "raw_decision" (upper), "final_decision" (upper), and top-level "score" echo.
- Add optional risk guard call; preserves stage='ok' to avoid regressions.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Tuple, Optional

# Import config-based risk checks (gracefully degrade if unavailable)
try:
    from ..run_once.risk import check_all as risk_check_all  # type: ignore
except Exception:
    def risk_check_all(_: Optional[str]):  # type: ignore
        return False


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

    # Config-driven risk block (no-network). False = ok; dict = blocked
    risk_block = risk_check_all(config_path)
    final_uc = decision_uc
    risk_info = {"ok": True, "reason": "ok"}

    if risk_block:
        # If any configured guard blocks, suppress trading action.
        final_uc = "NO_TRADE"
        risk_info = {
            "ok": False,
            "reason": f"{risk_block.get('which')}:{risk_block.get('reason')}",
        }
        # NEW: safely include metrics if provided by risk layer
        m = risk_block.get("metrics")
        if isinstance(m, dict):
            risk_info["metrics"] = m


    # Result payload (keeps old keys; adds canonical/diagnostic fields)
    result: Dict[str, Any] = {
        "stage": "ok",
        "epic": epic,
        "lookback": int(lookback),
        "thresholds": {"buy": float(buy_thr), "sell": float(sell_thr)},
        "size": float(size),
        "dry": bool(dry),
        # Back-compat field (unchanged semantics)
        "decision": decision_lc,          # "buy" | "sell" | "hold"
        # Added canonical fields
        "raw_decision": decision_uc,      # "BUY" | "SELL" | "NO_TRADE"
        "final_decision": final_uc,       # may be NO_TRADE if risk blocked
        "score": score,
        "sentiment": sentiment,
        "risk": risk_info,
    }

    # Optional CSV logging (unchanged)
    if log_dir:
        path = Path(log_dir)
        try:
            path.mkdir(parents=True, exist_ok=True)
            result["logs"] = {"dir": str(path)}

            trades_file = path / "trades.csv"
            header = "epic,decision,score,size,dry\n"
            row = f"{epic},{decision_lc},{score},{float(size)},{bool(dry)}\n"
            if not trades_file.exists():
                trades_file.write_text(header, encoding="utf-8")
            with trades_file.open("a", encoding="utf-8") as f:
                f.write(row)
        except Exception:
            # Logging must never break the run; omit logs on failure.
            pass

    return result
