import argparse
import json
from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class MarketEcho:
    stage: str
    epic: str


def cmd_market(args: argparse.Namespace) -> int:
    payload = MarketEcho(stage="ok", epic=args.epic)
    print(json.dumps(asdict(payload)))
    return 0


def add_market_subparser(subs: argparse._SubParsersAction) -> None:
    p = subs.add_parser("market", help="Echo market inputs (no network)")
    p.add_argument("--epic", required=True, help="IG market epic, e.g., IX.D.SPTRD.IFS.IP")
    p.set_defaults(func=cmd_market)
