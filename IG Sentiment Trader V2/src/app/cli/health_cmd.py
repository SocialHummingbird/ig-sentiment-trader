from __future__ import annotations
import argparse
import json
from argparse import _SubParsersAction
from pathlib import Path

from ..health.summary import summarize, to_text, to_html

SUBCOMMAND_NAME = "health"


def build_parser(subs: _SubParsersAction) -> None:
    # Guard against duplicate registration
    if hasattr(subs, "choices") and SUBCOMMAND_NAME in getattr(subs, "choices", {}):
        return
    p = subs.add_parser(SUBCOMMAND_NAME, help="Show health dashboard from logs")
    p.add_argument(
        "--logs-dir",
        default=str(Path("data/logs")),
        help="Path to logs directory (default: data/logs)",
    )
    p.add_argument(
        "--since", default=None, help='Filter from date "YYYY-MM-DD" or window like "7d"'
    )
    p.add_argument("--epic", default=None, help="Filter to a single EPIC/symbol")
    p.add_argument("--tail", type=int, default=20, help="How many recent rows to list")
    p.add_argument("--json", action="store_true", help="Emit JSON instead of text")
    p.add_argument("--html", default=None, help="Write HTML report to this path")
    p.set_defaults(func=run)  # FIXED: align with __main__.py


def run(args: argparse.Namespace) -> int:
    logs_dir = Path(args.logs_dir)
    info = summarize(logs_dir=logs_dir, since=args.since, epic=args.epic, tail=args.tail)

    if args.html:
        outp = Path(args.html)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(to_html(info), encoding="utf-8")
        print(f"Wrote HTML: {outp}")

    if args.json:
        print(json.dumps(info, indent=2, ensure_ascii=False))
    else:
        print(to_text(info))

    return 0
