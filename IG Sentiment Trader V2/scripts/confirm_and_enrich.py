#!/usr/bin/env python3
"""
confirm_and_enrich.py

Lightweight CLI to normalize a raw trade decision, optionally confirm with the
user, and append it to data/logs/trade_log.csv.

Schema (aligned with app.run_once.trade_log expectations):
    timestamp,epic,direction,size,reason,dry_run

Usage examples:
  # Provide everything via flags, skip interactive confirmation
  python scripts/confirm_and_enrich.py --epic "IX.D.SPTRD.IFS.IP" --decision BUY --size 1 --dry --reason "manual test" --yes

  # Read a JSON payload from a file, then confirm interactively
  python scripts/confirm_and_enrich.py --from-json examples/decision.json

  # Read JSON from STDIN
  type examples\\decision.json | python scripts/confirm_and_enrich.py --from-stdin
"""

from __future__ import annotations

import sys
import json
import csv
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Dict, Optional
import argparse

# Repo-relative trade log path used by the rest of the app/tests
TRADE_LOG = Path("data") / "logs" / "trade_log.csv"


def _canonical(decision: str) -> str:
    """
    Map arbitrary decision strings to canonical upper-case set used by the app.
    """
    s = (decision or "").strip().lower()
    if s in {"buy", "long"}:
        return "BUY"
    if s in {"sell", "short"}:
        return "SELL"
    return "NO_TRADE"


def _to_bool(v: Any) -> bool:
    if isinstance(v, bool):
        return v
    if v is None:
        return False
    return str(v).strip().lower() in {"1", "true", "t", "yes", "y"}


def _load_json_from_file(path: Path) -> Dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("JSON root must be an object")
    return data


def _load_json_from_stdin() -> Dict[str, Any]:
    text = sys.stdin.read()
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("JSON root must be an object")
    return data


def _enrich(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalize fields and add timestamp.
    Input keys we look for (case-insensitive):
      epic, decision, size, reason, dry
    """
    # allow various casings/aliases
    def g(*names, default=None):
        for n in names:
            if n in payload:
                return payload[n]
            # try case-insensitive
            for k in payload.keys():
                if k.lower() == n.lower():
                    return payload[k]
        return default

    epic = str(g("epic", default="")).strip()
    decision = _canonical(str(g("decision", "raw_decision", default="NO_TRADE")))
    size_raw = g("size", "qty", default=0.0)
    try:
        size = float(size_raw)
    except Exception:
        size = 0.0
    reason = str(g("reason", default="")).strip()
    dry = _to_bool(g("dry", "dry_run", default=False))

    now = datetime.now(timezone.utc).isoformat()

    return {
        "timestamp": now,
        "epic": epic,
        "direction": decision,   # keep name consistent with existing log CSV
        "size": size,
        "reason": reason,
        "dry_run": dry,
        "_pretty": {
            "final_decision": decision,
            "score": g("score", default=None),
        },
    }


def _confirm(enriched: Dict[str, Any]) -> bool:
    """
    Interactive confirmation. Returns True to proceed.
    """
    print("\nAbout to log trade:")
    print(f"  time      : {enriched['timestamp']}")
    print(f"  epic      : {enriched['epic']}")
    print(f"  decision  : {enriched['direction']}")
    print(f"  size      : {enriched['size']}")
    print(f"  dry_run   : {enriched['dry_run']}")
    if enriched.get("reason"):
        print(f"  reason    : {enriched['reason']}")
    ans = input("Proceed? [y/N]: ").strip().lower()
    return ans in {"y", "yes"}


def _append_csv(row: Dict[str, Any]) -> Path:
    TRADE_LOG.parent.mkdir(parents=True, exist_ok=True)
    new_file = not TRADE_LOG.exists()
    with TRADE_LOG.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["timestamp", "epic", "direction", "size", "reason", "dry_run"])
        w.writerow([row["timestamp"], row["epic"], row["direction"], row["size"], row["reason"], row["dry_run"]])
    return TRADE_LOG


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Confirm and enrich a trade decision, then append to trade_log.csv")
    src = p.add_mutually_exclusive_group()
    src.add_argument("--from-json", type=Path, help="Load decision JSON from file")
    src.add_argument("--from-stdin", action="store_true", help="Read decision JSON from STDIN")
    p.add_argument("--epic", help="Epic/symbol (if not using JSON input)")
    p.add_argument("--decision", help="BUY | SELL | NO_TRADE (if not using JSON input)")
    p.add_argument("--size", type=float, help="Order size (if not using JSON input)")
    p.add_argument("--dry", action="store_true", help="Mark as dry-run (if not using JSON input)")
    p.add_argument("--reason", default="", help="Optional reason/memo")
    p.add_argument("--yes", "-y", action="store_true", help="Do not ask for confirmation")
    args = p.parse_args(argv)

    # Build payload
    if args.from_json:
        payload = _load_json_from_file(args.from_json)
    elif args.from_stdin:
        payload = _load_json_from_stdin()
    else:
        payload = {
            "epic": args.epic or "",
            "decision": args.decision or "NO_TRADE",
            "size": args.size if args.size is not None else 0.0,
            "reason": args.reason or "",
            "dry": bool(args.dry),
        }

    enriched = _enrich(payload)

    # Minimal validation
    if not enriched["epic"]:
        print("ERROR: epic is required (via --epic or JSON).", file=sys.stderr)
        return 2

    if not args.yes:
        if not _confirm(enriched):
            print("Aborted. Nothing written.")
            return 1

    path = _append_csv(enriched)
    print(f"Logged to {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
