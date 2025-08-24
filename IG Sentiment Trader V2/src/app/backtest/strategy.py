from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, Any


@dataclass
class GateCfg:
    buy_thr: float = 0.10
    sell_thr: float = -0.10
    use_sentiment: bool = True


@dataclass
class TechCfg:
    sma_fast: int = 10
    sma_slow: int = 30
    rsi_window: int = 14
    rsi_buy_max: float = 60.0
    rsi_sell_min: float = 40.0


@dataclass
class Decision:
    action: str  # "BUY"|"SELL"|"HOLD"
    reason: str
    score: float


def sentiment_gate(score: float, cfg: GateCfg) -> str:
    if not cfg.use_sentiment:
        return "PASS"
    if score >= cfg.buy_thr:
        return "BUY_OK"
    if score <= cfg.sell_thr:
        return "SELL_OK"
    return "HOLD_ONLY"


def cross_signal(sma_f: float, sma_s: float) -> str:
    if any(map(lambda v: v is None, (sma_f, sma_s))):
        return "NONE"
    if sma_f > sma_s:
        return "BULL"
    if sma_f < sma_s:
        return "BEAR"
    return "NONE"


def decide(row: Dict[str, Any], gate: GateCfg, tech: TechCfg) -> Decision:
    # Inputs expected in row: close, sma_fast, sma_slow, rsi, sentiment
    smsig = cross_signal(row.get("sma_fast"), row.get("sma_slow"))
    sg = sentiment_gate(float(row.get("sentiment", 0.0)), gate)
    rsi = row.get("rsi")

    # Long-only baseline with symmetric sells allowed on exit
    if sg == "BUY_OK" and smsig == "BULL" and (rsi is None or rsi <= tech.rsi_buy_max):
        return Decision(
            "BUY", f"{smsig}+sentiment({sg})+rsi<=max", float(row.get("sentiment", 0.0))
        )
    if sg == "SELL_OK" and smsig == "BEAR" and (rsi is None or rsi >= tech.rsi_sell_min):
        return Decision(
            "SELL", f"{smsig}+sentiment({sg})+rsi>=min", float(row.get("sentiment", 0.0))
        )
    return Decision("HOLD", f"sg={sg}, smsig={smsig}", float(row.get("sentiment", 0.0)))
