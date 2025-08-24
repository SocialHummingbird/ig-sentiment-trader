from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import tomllib


@dataclass(frozen=True)
class RiskCfg:
    max_trades_per_day: int
    cooldown_minutes: int
    include_dry_run_in_counts: bool
    # optional
    max_concurrent_positions: int | None = None
    max_trades_per_run: int | None = None
    daily_loss_limit_gbp: float | None = None


@dataclass(frozen=True)
class TradingCfg:
    timezone: str
    window_local: str
    enforce_window: bool


@dataclass(frozen=True)
class GuardsCfg:
    require_both_windows_ok: bool
    block_unmapped_symbols: bool


class AppConfig:
    def __init__(self, path: Path) -> None:
        self._raw = tomllib.loads(Path(path).read_text(encoding="utf-8"))

        r = self._raw.get("risk", {})
        self.risk = RiskCfg(
            max_trades_per_day=r.get("max_trades_per_day", 5),
            cooldown_minutes=r.get("cooldown_minutes", 5),
            include_dry_run_in_counts=r.get("include_dry_run_in_counts", True),
            max_concurrent_positions=r.get("max_concurrent_positions"),
            max_trades_per_run=r.get("max_trades_per_run"),
            daily_loss_limit_gbp=r.get("daily_loss_limit_gbp"),
        )

        t = self._raw.get("trading", {})
        self.trading = TradingCfg(
            timezone=t.get("timezone", "Europe/London"),
            window_local=t.get("window_local", "08:00-21:00"),
            enforce_window=t.get("enforce_window", True),
        )

        self.markets: dict[str, dict] = self._raw.get("markets", {})
        self.symbols: dict[str, dict] = self._raw.get("symbols", {})
        g = self._raw.get("guards", {})
        self.guards = GuardsCfg(
            require_both_windows_ok=g.get("require_both_windows_ok", True),
            block_unmapped_symbols=g.get("block_unmapped_symbols", True),
        )
