# src/app/cli/__main__.py
from __future__ import annotations

import argparse
import sys

from .ig_cmd import add_ig_subparser
from .openai_cmd import add_openai_subparser
from .market_cmd import add_market_subparser
from .config_cmd import add_config_subparser
from .diag_cmd import add_diag_subparser
from .run_once_cmd import add_run_once_subparser
from .sentiment_cmd import add_sentiment_subparser
from .run_loop_cmd import build_parser as build_run_loop_parser



def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="app")

    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Path to TOML config; passed through to subcommands (e.g., run-once).",
    )

    subs = parser.add_subparsers(dest="cmd", required=True)

    # Wire subcommands
    add_ig_subparser(subs)
    add_openai_subparser(subs)
    add_market_subparser(subs)
    add_config_subparser(subs)
    add_diag_subparser(subs)
    add_run_once_subparser(subs)
    add_sentiment_subparser(subs)
    build_run_loop_parser(subs)   # ← missing line

    return parser


def main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    # Every subcommand stores a callable in args.func
    code = args.func(args)
    return int(code or 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
