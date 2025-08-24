from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, time
from typing import Iterable, Optional
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class MarketWindow:
    tz: str
    window: str  # "HH:MM-HH:MM"
    days: Iterable[str]  # ["Mon","Tue","Wed","Thu","Fri"]
    allow_prepost: bool = False


_DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _parse_hhmm(s: str) -> time:
    h, m = s.split(":")
    return time(int(h), int(m))


def parse_window_span(span: str) -> tuple[time, time]:
    a, b = span.split("-")
    return _parse_hhmm(a), _parse_hhmm(b)


def is_now_in_span(now_local: datetime, span: str) -> bool:
    start, end = parse_window_span(span)
    t = now_local.time()
    return (start <= t <= end) if start <= end else (t >= start or t <= end)


def day_ok(now_local: datetime, days: Iterable[str]) -> bool:
    return _DOW[now_local.weekday()] in set(days)


def now_in_market_window(now_utc: datetime, mw: MarketWindow) -> bool:
    tz = ZoneInfo(mw.tz)
    loc = now_utc.astimezone(tz)
    return day_ok(loc, mw.days) and is_now_in_span(loc, mw.window)


def now_in_local_window(now_utc: datetime, tz: str, span: str) -> bool:
    loc = now_utc.astimezone(ZoneInfo(tz))
    return is_now_in_span(loc, span)


def resolve_market_for_symbol(
    symbol: str, cfg_symbols: dict[str, dict], default: Optional[str] = None
) -> Optional[str]:
    entry = cfg_symbols.get(symbol)
    if entry and "market" in entry:
        return entry["market"]
    return default
