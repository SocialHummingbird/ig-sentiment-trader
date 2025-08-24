from __future__ import annotations
import argparse
import json
from argparse import _SubParsersAction
from pathlib import Path

from ..backtest.engine import (
    load_price_sentiment,
    enrich_indicators,
    run_backtest,
    write_equity_csv,
    BTConfig,
)
from ..backtest.strategy import GateCfg, TechCfg

SUBCOMMAND_NAME = "backtest"


def build_parser(subs: _SubParsersAction) -> None:
    if hasattr(subs, "choices") and SUBCOMMAND_NAME in getattr(subs, "choices", {}):
        return
    p = subs.add_parser(SUBCOMMAND_NAME, help="Run SMA/RSI + sentiment-gate backtest on CSV")
    p.add_argument("--csv", required=True, help="Input CSV with columns: timestamp,close,sentiment")
    p.add_argument("--out", default="data/logs/backtest_equity.csv", help="Output equity CSV path")
    p.add_argument("--buy-thr", type=float, default=0.10)
    p.add_argument("--sell-thr", type=float, default=-0.10)
    p.add_argument("--sma-fast", type=int, default=10)
    p.add_argument("--sma-slow", type=int, default=30)
    p.add_argument("--rsi", type=int, default=14, dest="rsi_win")
    p.add_argument("--start-cash", type=float, default=10_000.0)
    p.add_argument("--fee-bps", type=float, default=5.0, help="per side total bps; used with slip")
    p.add_argument("--slip-bps", type=float, default=5.0)
    p.add_argument("--pos-frac", type=float, default=1.0)
    p.add_argument("--json", action="store_true", help="Print JSON summary to stdout")
    p.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    csv_path = Path(args.csv)
    rows = load_price_sentiment(csv_path)
    enrich_indicators(rows, args.sma_fast, args.sma_slow, args.rsi_win)
    gate = GateCfg(buy_thr=args.buy_thr, sell_thr=args.sell_thr, use_sentiment=True)
    tech = TechCfg(sma_fast=args.sma_fast, sma_slow=args.sma_slow, rsi_window=args.rsi_win)
    cfg = BTConfig(
        start_cash=args.start_cash,
        fee_perc=args.fee_bps / 10_000.0,
        slip_perc=args.slip_bps / 10_000.0,
        position_frac=args.pos_frac,
    )
    traced, metrics = run_backtest(rows, gate, tech, cfg)
    write_equity_csv(Path(args.out), traced)
    if args.json:
        print(json.dumps(metrics.__dict__, indent=2))
    return 0
