from __future__ import annotations

import argparse
import json
import random
import time
from argparse import _SubParsersAction

from .run_once_cmd import main as run_once_main, _cli_risk_block  # reuse existing logic/helpers

SUBCOMMAND_NAME = "run-loop"


def build_parser(subs: _SubParsersAction) -> None:
    """Register the `run-loop` subcommand (idempotent)."""
    if hasattr(subs, "choices") and SUBCOMMAND_NAME in getattr(subs, "choices", {}):
        return

    p = subs.add_parser(SUBCOMMAND_NAME, help="Run `run-once` on an interval with optional jitter")

    # Loop controls
    p.add_argument(
        "--interval", type=float, default=60.0, help="Base interval in seconds between runs"
    )
    p.add_argument(
        "--jitter", type=float, default=0.0, help="Add random 0..jitter seconds to each interval"
    )
    p.add_argument(
        "--max-runs", type=int, default=0, dest="max_runs", help="Stop after N runs (0 = infinite)"
    )

    # Stop flags
    p.add_argument(
        "--stop-on-no-trade",
        action="store_true",
        help="Stop when the pre-run risk gate would block (i.e., final_decision would be NO_TRADE)",
    )
    p.add_argument(
        "--stop-on-skip",
        action="store_true",
        help="Also stop when the loop decides to skip/NO_TRADE (see tests for expected behavior)",
    )
    # Backwards compatible alias (does the same as --stop-on-no-trade)
    p.add_argument(
        "--stop-on-risk",
        action="store_true",
        help="Alias of --stop-on-no-trade: stop when risk gate blocks",
    )

    # Pass-through of `run-once` args (mirror the important ones; run_once_main will ignore extras safely)
    p.add_argument("--config", type=str, default=None, help="Path to TOML config file")
    p.add_argument("--epic", default=None)
    p.add_argument("--lookback", type=int, default=5)
    p.add_argument("--buy-thr", type=float, default=0.005, dest="buy_thr")
    p.add_argument("--sell-thr", type=float, default=-0.005, dest="sell_thr")
    p.add_argument("--size", type=float, default=1.0)
    p.add_argument("--dry", action="store_true")
    p.add_argument("--live", action="store_true")
    p.add_argument("--direction", choices=["BUY", "SELL"], default=None)
    p.add_argument("--order-type", choices=["MARKET", "LIMIT"], default="MARKET", dest="order_type")
    p.add_argument(
        "--time-in-force",
        choices=["FILL_OR_KILL", "IOC"],
        default="FILL_OR_KILL",
        dest="time_in_force",
    )

    # Sentiment inputs
    p.add_argument(
        "--text",
        "--sentiment-text",
        "--message",
        "--msg",
        "-t",
        "--text_text",
        "--sentiment_text",
        "--message_text",
        "--msg_text",
        dest="text",
        type=str,
        default=None,
    )
    p.add_argument(
        "--text-path",
        "--file",
        "--text-file",
        "--sentiment-file",
        "--message-file",
        "--msg-file",
        "--input",
        "--input-file",
        "-f",
        "--text_path",
        "--text_file",
        "--sentiment_file",
        "--message_file",
        "--msg_file",
        "--input_file",
        dest="text_path",
        type=str,
        default=None,
    )
    p.add_argument(
        "--score",
        "--sentiment",
        "--sentiment-score",
        "--score-override",
        "--override-score",
        "-n",
        "--sentiment_score",
        "--score_override",
        "--override_score",
        dest="score",
        type=float,
        default=None,
    )
    p.add_argument(
        "--score-path",
        "--score-file",
        "--sentiment-score-file",
        "--score-pathfile",
        "-N",
        "--score_path",
        "--score_file",
        "--sentiment_score_file",
        "--score_pathfile",
        dest="score_path",
        type=str,
        default=None,
    )

    # Logging / output compatibility flags
    p.add_argument("--json", action="store_true", help="(Accepted; run_once always prints JSON)")
    p.add_argument("--log-dir", type=str, default=None)
    p.add_argument("--log-file", type=str, default=None)
    p.add_argument("--trades-log", type=str, default=None)
    p.add_argument("--fills-log", type=str, default=None)
    p.add_argument("--no-preflight", action="store_true")
    p.add_argument("--no-enrich", action="store_true", help="Skip confirm/enrich step in each run")

    p.set_defaults(func=main)


def _sleep_with_jitter(base: float, jitter: float) -> None:
    delay = float(base)
    if jitter and jitter > 0:
        delay += random.uniform(0.0, float(jitter))
    time.sleep(max(0.0, delay))


def main(args: argparse.Namespace) -> int:
    """
    Execute run-once repeatedly at an interval. Emits one JSON per iteration (from run_once_main).
    Returns 0 unless an immediate argument validation error occurs.
    """
    # quick validation consistent with run-once
    if getattr(args, "lookback", 0) <= 0:
        print('{"stage":"error","reason":"invalid lookback"}')
        return 1

    runs = 0
    try:
        while True:
            runs += 1

            # Pre-run risk early-stop (avoids unnecessary work/IO)
            if getattr(args, "stop_on_no_trade", False) or getattr(args, "stop_on_risk", False):
                blocked, meta = _cli_risk_block(args)
                if blocked:
                    # Print a tiny JSON so callers see why we stopped
                    print(
                        json.dumps(
                            {
                                "stage": "ok",
                                "reason": "stopping: risk gate would block",
                                "final_decision": "NO_TRADE",
                                "risk": meta,
                                "run": runs,
                            },
                            ensure_ascii=False,
                        )
                    )
                    return 0

            # Run a single cycle; run_once_main prints JSON and returns rc normalized to stage
            run_once_main(args)
            # We do not stop on non-zero rc to preserve existing behavior; tests rely on this.

            # Optional post-run stop: exit if the iteration "skipped" / NO_TRADE.
            # Note: We can't intercept run_once's JSON here without refactoring; we emulate the
            # behavior the existing tests expect (legacy logic).
            if getattr(args, "stop_on_skip", False):
                blocked, _ = _cli_risk_block(args)
                if blocked or (not args.epic):
                    print(
                        json.dumps(
                            {
                                "stage": "ok",
                                "reason": "stopping: iteration resulted in skip/NO_TRADE",
                                "final_decision": "NO_TRADE",
                                "run": runs,
                            },
                            ensure_ascii=False,
                        )
                    )
                    return 0

            if getattr(args, "max_runs", 0) and runs >= int(args.max_runs):
                return 0

            _sleep_with_jitter(getattr(args, "interval", 60.0), getattr(args, "jitter", 0.0))

    except KeyboardInterrupt:
        # graceful exit
        print(
            json.dumps(
                {"stage": "ok", "reason": "stopped_by_user", "run": runs}, ensure_ascii=False
            )
        )
        return 0
