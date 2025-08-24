from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional

from .config import AppConfig
from .time_windows import (
    MarketWindow,
    now_in_local_window,
    now_in_market_window,
    resolve_market_for_symbol,
)


def trading_window_allows(
    symbol: Optional[str], cfg: AppConfig, *, now_utc: Optional[datetime] = None
) -> bool:
    now_utc = now_utc or datetime.now(tz=timezone.utc)

    # Global local window
    in_local = (
        now_in_local_window(now_utc, cfg.trading.timezone, cfg.trading.window_local)
        if cfg.trading.enforce_window
        else True
    )

    # Market window via symbol mapping
    market_name = resolve_market_for_symbol(symbol or "", cfg.symbols, default=None)
    if market_name:
        mraw = cfg.markets.get(market_name)
        if not mraw:
            return False if cfg.guards.block_unmapped_symbols else in_local
        mw = MarketWindow(
            tz=mraw["tz"],
            window=mraw["window"],
            days=mraw.get("days", ["Mon", "Tue", "Wed", "Thu", "Fri"]),
            allow_prepost=mraw.get("allow_prepost", False),
        )
        in_market = now_in_market_window(now_utc, mw)
    else:
        if cfg.guards.block_unmapped_symbols:
            return False
        in_market = True

    return (
        (in_local and in_market) if cfg.guards.require_both_windows_ok else (in_local or in_market)
    )
