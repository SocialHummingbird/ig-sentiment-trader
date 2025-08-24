from __future__ import annotations
import argparse
import csv
import shutil
import time
from pathlib import Path

EXPECTED_FIELDS = [
    "timestamp",
    "epic",
    "decision",
    "raw_decision",
    "final_decision",
    "score",
    "risk.ok",
    "risk.reason",
]


def detect_header(path: Path) -> list[str] | None:
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8", newline="") as f:
            first = f.readline()
            if not first:
                return None
            # crude: split on commas, strip
            cols = [c.strip() for c in first.strip().split(",")]
            # sanity: headers shouldn’t contain spaces-only or long numeric blobs
            if len(cols) == 1 and cols[0] == "":
                return None
            return cols
    except Exception:
        return None


def has_expected(cols: list[str] | None) -> bool:
    if not cols:
        return False
    s = set(cols)
    return any(h in s for h in EXPECTED_FIELDS)


def rewrite_header(path: Path, backup: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and backup:
        ts = time.strftime("%Y%m%d_%H%M%S")
        bak = path.with_suffix(path.suffix + f".bak.{ts}")
        shutil.copy2(path, bak)
        print(f"[backup] {path} -> {bak}")

    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(EXPECTED_FIELDS)
    print(f"[write] header -> {path}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Repair trade_log.csv header if malformed.")
    ap.add_argument("--logs-dir", default="data/logs", help="Directory containing trade_log.csv")
    ap.add_argument(
        "--no-backup", action="store_true", help="Do not write a .bak copy before rewriting"
    )
    args = ap.parse_args(argv)

    logs = Path(args.logs_dir)
    trade_csv = logs / "trade_log.csv"

    cols = detect_header(trade_csv)
    if has_expected(cols):
        print(f"[ok] Existing header looks fine: {cols}")
        return 0

    print(f"[fix] Rewriting header for {trade_csv} (was: {cols})")
    rewrite_header(trade_csv, backup=not args.no_backup)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
