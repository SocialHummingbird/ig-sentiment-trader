import csv
import os
from datetime import datetime

TRADE_FILE = os.path.join("data", "trades", "trades.csv")

def ensure_header(path: str):
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "epic", "direction", "size", "reason", "dry_run"])

def log_trade(epic: str, direction: str, size: float, reason: str, dry_run: bool):
    ensure_header(TRADE_FILE)
    with open(TRADE_FILE, "a", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            datetime.utcnow().isoformat(),
            epic,
            direction,
            size,
            reason,
            dry_run,
        ])
