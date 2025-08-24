from __future__ import annotations
import csv
import math
import io
from dataclasses import dataclass
from pathlib import Path
from typing import List, Dict, Any, Tuple

from .indicators import sma, rsi
from .strategy import GateCfg, TechCfg, decide


@dataclass
class BTConfig:
    start_cash: float = 10_000.0
    fee_perc: float = 0.0005  # 5 bps per trade (spread/fees combined proxy)
    slip_perc: float = 0.0005  # 5 bps slippage proxy
    position_frac: float = 1.0  # 1.0 = fully invested when BUY
    allow_short: bool = False  # reserved (not used yet)


@dataclass
class BTMetrics:
    trades: int
    wins: int
    losses: int
    profit_factor: float
    win_rate: float
    rr_net: float
    max_dd: float
    sharpe_daily: float
    equity_end: float


# ---------- helpers ----------


def _drawdown(equity: List[float]) -> float:
    peak, max_dd = -math.inf, 0.0
    for v in equity:
        peak = max(peak, v)
        dd = 0.0 if peak <= 0 else 1.0 - (v / peak)
        max_dd = max(max_dd, dd)
    return max_dd


def _sharpe_daily(equity: List[float]) -> float:
    if len(equity) < 2:
        return 0.0
    rets = [
        (equity[i] - equity[i - 1]) / equity[i - 1]
        for i in range(1, len(equity))
        if equity[i - 1] > 0
    ]
    if not rets:
        return 0.0
    mu = sum(rets) / len(rets)
    var = sum((r - mu) ** 2 for r in rets) / (len(rets) - 1) if len(rets) > 1 else 0.0
    sd = math.sqrt(var)
    return 0.0 if sd == 0 else mu / sd


def _open_text_any_encoding(p: Path) -> io.StringIO:
    """
    Decode file bytes against common encodings first, then wrap in StringIO.
    This prevents mid-iteration decode failures with csv.DictReader.
    """
    data = p.read_bytes()
    # Prefer BOM-aware codecs first
    encodings = ("utf-8-sig", "utf-8", "utf-16", "utf-16-le", "utf-16-be", "cp1252")
    last_err: Exception | None = None
    for enc in encodings:
        try:
            text = data.decode(enc)  # strict
            return io.StringIO(text)
        except Exception as e:
            last_err = e
    raise RuntimeError(f"Failed to decode CSV with common encodings: {p}") from last_err


def _safe_float(name: str, value: Any, row_idx: int) -> float:
    try:
        return float(value)
    except Exception as e:
        raise ValueError(f"Row {row_idx}: cannot parse {name}='{value}' as float") from e


# ---------- IO / enrichment ----------


def load_price_sentiment(csv_path: Path) -> List[Dict[str, Any]]:
    """
    Expected columns (case-insensitive, trimmed): timestamp, close, [sentiment]
    - sentiment in [-1, 1]; missing → 0.0
    - tolerant to BOM/Excel encodings and header capitalization/whitespace
    """
    rows: List[Dict[str, Any]] = []
    with _open_text_any_encoding(csv_path) as f:
        r = csv.DictReader(f)
        if not r.fieldnames:
            return rows
        # Strip BOM (\ufeff) and whitespace
        norm = {h.lstrip("\ufeff").strip().lower(): h for h in r.fieldnames}

        # Map normalized name → original header key
        inv = {k: v for k, v in norm.items()}
        if not {"timestamp", "close"}.issubset(inv.keys()):
            raise ValueError(f"CSV must include headers: ['timestamp','close']; got {r.fieldnames}")

        ts_key = inv["timestamp"]
        cl_key = inv["close"]
        se_key = inv.get("sentiment", None)

        for i, row in enumerate(r, start=2):  # header=1, first data row=2
            ts = (row.get(ts_key) or "").strip()
            close = _safe_float("close", row.get(cl_key), i)
            sent = 0.0 if se_key is None else _safe_float("sentiment", (row.get(se_key) or 0.0), i)
            rows.append({"timestamp": ts, "close": close, "sentiment": sent})
    return rows


def enrich_indicators(
    rows: List[Dict[str, Any]], sma_fast: int, sma_slow: int, rsi_win: int
) -> None:
    if not rows:
        return
    closes = [row["close"] for row in rows]
    sf = sma(closes, sma_fast)
    ss = sma(closes, sma_slow)
    r = rsi(closes, rsi_win)
    for i, row in enumerate(rows):
        row["sma_fast"] = sf[i] if math.isfinite(sf[i]) else None
        row["sma_slow"] = ss[i] if math.isfinite(ss[i]) else None
        row["rsi"] = r[i] if math.isfinite(r[i]) else None


# ---------- engine ----------


def run_backtest(
    rows: List[Dict[str, Any]], gate: GateCfg, tech: TechCfg, cfg: BTConfig
) -> Tuple[List[Dict[str, Any]], BTMetrics]:
    cash = cfg.start_cash
    qty = 0.0
    entry_price: float | None = None
    equity_curve: List[float] = []
    wins = losses = 0
    net_R_list: List[float] = []
    trades = 0  # NOTE: counts entries + exits (round-trip = 2)

    for row in rows:
        price = row["close"]
        decision = decide(row, gate, tech)
        equity = cash + (qty * price)
        equity_curve.append(equity)
        row["decision"] = decision.action
        row["reason"] = decision.reason
        row["equity"] = equity

        if decision.action == "BUY" and qty == 0.0:
            alloc = cash * cfg.position_frac
            if alloc > 0:
                fills_price = price * (1 + cfg.slip_perc + cfg.fee_perc)
                qty = alloc / fills_price
                cash -= qty * fills_price
                entry_price = fills_price
                trades += 1
        elif decision.action == "SELL" and qty > 0.0:
            exit_price = price * (1 - cfg.slip_perc - cfg.fee_perc)
            base = entry_price or exit_price
            R = (exit_price - base) / base
            net_R_list.append(R)  # fees/slip already included in fills/exits
            pnl = (exit_price - base) * qty
            if pnl >= 0:
                wins += 1
            else:
                losses += 1
            cash += qty * exit_price
            qty = 0.0
            entry_price = None
            trades += 1

    # Mark-to-market at end (no extra fees)
    if qty > 0.0 and rows:
        last_price = rows[-1]["close"]
        equity_curve[-1] = cash + qty * last_price

    # ---------- metrics ----------
    win_rate = (wins / max(1, wins + losses)) * 100.0
    pos = [r for r in net_R_list if r > 0]
    neg = [-r for r in net_R_list if r < 0]
    profit_factor = (sum(pos) / max(1e-9, sum(neg))) if net_R_list else 0.0
    avg_win = (sum(pos) / len(pos)) if pos else 0.0
    avg_loss = (sum(neg) / len(neg)) if neg else 0.0
    rr_net = avg_win - avg_loss  # net average R difference
    max_dd = _drawdown(equity_curve)
    sharpe = _sharpe_daily(equity_curve)
    equity_end = equity_curve[-1] if equity_curve else cfg.start_cash

    metrics = BTMetrics(
        trades=trades,
        wins=wins,
        losses=losses,
        profit_factor=profit_factor,
        win_rate=win_rate,
        rr_net=rr_net,
        max_dd=max_dd,
        sharpe_daily=sharpe,
        equity_end=equity_end,
    )
    return rows, metrics


def write_equity_csv(out_path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        return
    cols = [
        "timestamp",
        "close",
        "sma_fast",
        "sma_slow",
        "rsi",
        "sentiment",
        "decision",
        "reason",
        "equity",
    ]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in cols})
