from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

# try normal import, else fallback
try:
    from .trade_log import ensure_parent_dir
except ImportError:

    def ensure_parent_dir(path: str | Path) -> None:
        p = Path(path)
        target = p if p.suffix == "" else p.parent
        target.mkdir(parents=True, exist_ok=True)


from .logging import append_trade_fill_row


@dataclass(frozen=True)
class ConfirmResult:
    ok: bool
    reason: str
    deal_reference: Optional[str]
    payload: Dict[str, Any]


def _extract_deal_ref(order_result: Dict[str, Any]) -> Optional[str]:
    # Accept either our normalized shape or passthrough broker echo
    try:
        br = order_result.get("broker") or {}
        open_resp = br.get("open_response") or {}
        return open_resp.get("dealReference") or order_result.get("dealReference")
    except Exception:
        return None


def confirm_order_offline(order_result: Dict[str, Any]) -> ConfirmResult:
    """
    Offline-safe "confirm": we don't hit the network; we normalize/echo.
    If a dealReference exists, we mark ok=True. Otherwise ok=False with reason.
    """
    dr = _extract_deal_ref(order_result) if order_result else None
    if not dr:
        return ConfirmResult(
            ok=False, reason="no_deal_reference", deal_reference=None, payload={"confirmed": False}
        )
    return ConfirmResult(
        ok=True, reason="ok", deal_reference=dr, payload={"confirmed": True, "dealReference": dr}
    )


def confirm_and_enrich(
    order_result: Dict[str, Any],
    *,
    enrich: bool,
    log_dir: Optional[Path] = None,
    now: Optional[datetime] = None,
) -> ConfirmResult:
    """
    - Confirm (offline) and optionally enrich logs (trades_fills.csv).
    - Default location: data/logs/trades_fills.csv
    - Only writes a fills row if enrichment is enabled AND a dealReference exists.
    """
    base = log_dir or Path("data/logs")
    now = now or datetime.now(timezone.utc)

    confirm = confirm_order_offline(order_result)

    if enrich and confirm.ok and confirm.deal_reference:
        append_trade_fill_row(
            log_dir=base,
            when=now,
            deal_reference=confirm.deal_reference,
            status="CONFIRMED",
            meta={"source": "run_once", "mode": "offline"},
        )

    return confirm
