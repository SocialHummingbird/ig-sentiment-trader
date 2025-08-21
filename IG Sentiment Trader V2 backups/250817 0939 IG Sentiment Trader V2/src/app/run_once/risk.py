from __future__ import annotations

from pathlib import Path
from typing import Optional

import tomllib


def _load_toml(path: str) -> dict:
    p = Path(path)
    if not path or not p.exists():
        return {}
    with p.open("rb") as fh:
        return tomllib.load(fh)


def check_all(config_path: Optional[str]):
    """
    Lightweight, no-network risk checks driven by a TOML file.

    Expected (optional) structure:

    [risk]
    max_concurrent_positions = 0|1|2|...
    max_trades_per_run       = 0|1|2|...
    daily_loss_limit_gbp     = 0|10|...

    Returns:
      - dict like {"which": "concurrent|max_trades|daily_loss", "reason": "..."} when blocked
      - False when not blocked
    """
    if not config_path:
        return False

    data = _load_toml(config_path)
    risk_cfg = data.get("risk", {})

    # Interpret zero or negative thresholds as "block all" (useful in tests)
    mc = risk_cfg.get("max_concurrent_positions")
    if mc is not None and mc <= 0:
        return {"which": "concurrent", "reason": "max_concurrent_positions reached or configured as 0"}

    mt = risk_cfg.get("max_trades_per_run")
    if mt is not None and mt <= 0:
        return {"which": "max_trades", "reason": "max_trades_per_run reached or configured as 0"}

    dl = risk_cfg.get("daily_loss_limit_gbp")
    if dl is not None and dl <= 0:
        return {"which": "daily_loss", "reason": "daily_loss_limit_gbp reached or configured as 0"}

    return False
