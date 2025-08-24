from __future__ import annotations
from typing import Iterable, List
import math


def sma(series: Iterable[float], window: int) -> List[float]:
    buf, out, s = [], [], 0.0
    for x in series:
        buf.append(float(x))
        s += buf[-1]
        if len(buf) > window:
            s -= buf.pop(0)
        out.append(s / window if len(buf) == window else math.nan)
    return out


def rsi(prices: Iterable[float], window: int = 14) -> List[float]:
    prices = [float(p) for p in prices]
    if not prices:
        return []
    gains, losses = [0.0], [0.0]
    for i in range(1, len(prices)):
        d = prices[i] - prices[i - 1]
        gains.append(max(d, 0.0))
        losses.append(-min(d, 0.0))
    avg_g, avg_l = [], []
    g_run, l_run = 0.0, 0.0
    for i in range(len(gains)):
        g_run += gains[i]
        l_run += losses[i]
        if i >= window:
            g_run -= gains[i - window]
            l_run -= losses[i - window]
        if i + 1 >= window:
            avg_g.append(g_run / window)
            avg_l.append(l_run / window)
        else:
            avg_g.append(math.nan)
            avg_l.append(math.nan)
    rsi_vals: List[float] = []
    for gain, loss in zip(avg_g, avg_l):
        if not math.isfinite(gain) or not math.isfinite(loss) or (gain == 0 and loss == 0):
            rsi_vals.append(math.nan)
        else:
            rs = gain / loss if loss > 1e-12 else float("inf")
            rsi_vals.append(100.0 - (100.0 / (1.0 + rs)))
    return rsi_vals
