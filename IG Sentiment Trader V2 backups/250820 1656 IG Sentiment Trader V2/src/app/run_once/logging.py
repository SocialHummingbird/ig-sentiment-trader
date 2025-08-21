# src/app/run_once/logging.py
from __future__ import annotations

import csv
import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class ThresholdsLike:
    buy: float
    sell: float


class TradeLogger:
    """
    Appends each decision to:
      - CSV: trades.csv
      - JSONL: trades.jsonl
    Ensures headers/dirs exist. Pure local; safe for CI and --dry.
    """

    def __init__(self, directory: Path):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.csv_path = self.dir / "trades.csv"
        self.jsonl_path = self.dir / "trades.jsonl"

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    def _row(self, **kw: Any) -> dict[str, Any]:
        return kw

    def log_decision(
        self,
        *,
        epic: str,
        decision: str,
        score: float,
        magnitude: float,
        lookback: int,
        thresholds: ThresholdsLike,
        dry: bool,
        reason: str,
        sentiment_source: str,
    ) -> None:
        row = self._row(
            run_id=str(uuid.uuid4()),
            ts_utc=self._now_iso(),
            epic=epic,
            decision=decision,
            score=score,
            magnitude=magnitude,
            lookback=lookback,
            buy_thr=thresholds.buy,
            sell_thr=thresholds.sell,
            dry=dry,
            reason=reason,
            sentiment_source=sentiment_source,
        )

        # CSV
        headers = [
            "run_id",
            "ts_utc",
            "epic",
            "decision",
            "score",
            "magnitude",
            "lookback",
            "buy_thr",
            "sell_thr",
            "dry",
            "reason",
            "sentiment_source",
        ]
        write_header = not self.csv_path.exists()
        with self.csv_path.open("a", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=headers)
            if write_header:
                w.writeheader()
            w.writerow(row)

        # JSONL
        with self.jsonl_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")

# ---- Fills logging (post-order confirm/enrich) ----------------------------

def _fills_path(log_dir: Path | None = None) -> Path:
    base = Path("data/logs") if log_dir is None else Path(log_dir)
    return base / "trades_fills.csv"

def _json_dumps_safe(obj: Any) -> str:
    try:
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    except Exception:
        return "{}"

def append_trade_fill_row(
    *,
    log_dir: Path,
    when: datetime,           # uses the existing import: from datetime import datetime, timezone
    deal_reference: str,
    status: str,
    meta: dict[str, Any] | None = None,
) -> None:
    """Append a normalized fills row (creates header if new)."""
    meta = meta or {}
    path = _fills_path(log_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if write_header:
            w.writerow(["ts_iso", "deal_reference", "status", "meta_json"])
        w.writerow([when.isoformat(), deal_reference, status, _json_dumps_safe(meta)])
