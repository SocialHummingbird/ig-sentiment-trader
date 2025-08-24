#!/usr/bin/env python3
from __future__ import annotations

import sys
import json
import csv
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Dict, Optional
import argparse

# Canonical outputs
TRADES = Path("data") / "logs" / "trades.csv"
FILLS = Path("data") / "logs" / "trades_fills.csv"

TRADE_FIELDS = ["timestamp", "epic", "decision", "final_decision", "score", "size", "dry"]
FILL_FIELDS = ["timestamp", "epic", "deal_reference", "status", "enriched", "reason"]


def _ensure_header(path: Path, fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8").strip() == "":
        with path.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerow(fields)


def _canonical_decision(v: str) -> str:
    s = (v or "").strip().lower()
    if s in {"buy", "long"}:
        return "BUY"
    if s in {"sell", "short"}:
        return "SELL"
    if s in {"no_trade", "no-trade", "hold", "none", "skip"}:
        return "NO_TRADE"
    return "NO_TRADE"


def _to_bool(v: Any) -> bool:
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in {"1", "true", "t", "yes", "y"}


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except Exception:
        return default


def _load_json(path: Optional[Path], from_stdin: bool) -> Dict[str, Any]:
    if path:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    if from_stdin:
        return json.loads(sys.stdin.read())
    return {}


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Confirm + enrich a trade; write fills and optionally trades."
    )
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--from-json", type=Path)
    g.add_argument("--from-stdin", action="store_true")
    ap.add_argument("--epic")
    ap.add_argument("--decision")
    ap.add_argument("--size", type=float)
    ap.add_argument("--score", type=float)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--reason", default="")
    ap.add_argument("--deal-ref", "--deal-reference", dest="deal_ref", default=None)
    ap.add_argument("--yes", "-y", action="store_true", help="Skip interactive confirmation")
    ap.add_argument("--write-trade", action="store_true", help="Also append to trades.csv")
    args = ap.parse_args(argv)

    payload = _load_json(args.from_json, args.from_stdin)
    # overlay CLI flags
    if args.epic is not None:
        payload["epic"] = args.epic
    if args.decision is not None:
        payload["decision"] = args.decision
    if args.size is not None:
        payload["size"] = args.size
    if args.score is not None:
        payload["score"] = args.score
    if args.dry:
        payload["dry"] = True
    if args.reason:
        payload["reason"] = args.reason
    if args.deal_ref:
        payload["deal_reference"] = args.deal_ref

    epic = str(payload.get("epic", "")).strip()
    if not epic:
        print("ERROR: epic is required.", file=sys.stderr)
        return 2

    decision = _canonical_decision(str(payload.get("decision", "NO_TRADE")))
    size = _to_float(payload.get("size", 0))
    score = _to_float(payload.get("score", 0))
    dry = _to_bool(payload.get("dry", False))
    reason = str(payload.get("reason", "")).strip()
    deal_ref = payload.get("deal_reference") or payload.get("dealReference")

    if not args.yes:
        print(f"About to log: epic={epic} decision={decision} size={size} dry={dry}")
        ans = input("Proceed? [y/N]: ").strip().lower()
        if ans not in {"y", "yes"}:
            print("Aborted. Nothing written.")
            return 1

    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    wrote_any = False

    if deal_ref:
        _ensure_header(FILLS, FILL_FIELDS)
        with FILLS.open("a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FILL_FIELDS)
            w.writerow(
                {
                    "timestamp": now,
                    "epic": epic,
                    "deal_reference": str(deal_ref),
                    "status": "ok",
                    "enriched": True,
                    "reason": reason,
                }
            )
        wrote_any = True

    write_trade_flag = getattr(args, "write_tradie", False) or getattr(args, "write_trade", False)
    if write_trade_flag:
        _ensure_header(TRADES, TRADE_FIELDS)
        with TRADES.open("a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=TRADE_FIELDS, extrasaction="ignore")
            w.writerow(
                {
                    "timestamp": now,
                    "epic": epic,
                    "decision": decision.lower() if decision != "NO_TRADE" else "hold",
                    "final_decision": decision,
                    "score": score,
                    "size": size,
                    "dry": dry,
                }
            )
        wrote_any = True

    if not wrote_any:
        print("Nothing written (no deal_reference and --write-trade not set).")
    else:
        print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
