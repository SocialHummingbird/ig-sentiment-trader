from __future__ import annotations
from pathlib import Path
import tomllib


class ConfigError(ValueError):
    pass


def load_config(path: str | Path) -> dict:
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"Config not found: {p}")
    with p.open("rb") as f:
        return tomllib.load(f)


def validate_config(cfg: dict) -> dict:
    if not isinstance(cfg, dict):
        raise ConfigError("Config root must be a table")
    strategy = cfg.get("strategy", {})
    thresholds = cfg.get("thresholds", {})
    if not isinstance(strategy, dict) or not isinstance(thresholds, dict):
        raise ConfigError("Missing [strategy] or [thresholds] tables")

    lookback = strategy.get("lookback")
    if not isinstance(lookback, int) or lookback < 1:
        raise ConfigError("strategy.lookback must be int >= 1")

    for k in ("buy", "sell"):
        v = thresholds.get(k)
        if not isinstance(v, (int, float)):
            raise ConfigError(f"thresholds.{k} must be number")

    return {
        "strategy": {"lookback": lookback},
        "thresholds": {"buy": float(thresholds["buy"]), "sell": float(thresholds["sell"])},
    }
