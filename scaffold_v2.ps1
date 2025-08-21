# scaffold_v2.ps1 — create a minimal V2 skeleton (local only)
$ROOT = "C:\dev\IG\IG Sentiment Trader V2"

# --- directories ---
$dirs = @(
  "$ROOT\config",
  "$ROOT\src\app",
  "$ROOT\src\brokers\ig",
  "$ROOT\src\brokers",
  "$ROOT\src\signals",
  "$ROOT\src\sentiment",
  "$ROOT\src\risk",
  "$ROOT\src\io",
  "$ROOT\src\utils",
  "$ROOT\scripts",
  "$ROOT\tests",
  "$ROOT\data\logs",
  "$ROOT\data\cache",
  "$ROOT\data\tmp"
)
$dirs | ForEach-Object { New-Item -ItemType Directory -Force $_ | Out-Null }

# --- top-level files ---
@"
# IG Sentiment Trader V2

Minimal scaffold. See STRUCTURE.txt for the full plan.

## Quickstart
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m src.app.cli run-once --config config\default.toml
"@ | Set-Content -Encoding UTF8 "$ROOT\README.md"

@"
requests>=2.31
pandas>=2.2
python-dateutil>=2.8
"@ | Set-Content -Encoding UTF8 "$ROOT\requirements.txt"

@"
# OS / IDE
.vscode/
.DS_Store
Thumbs.db

# Python
.venv/
__pycache__/
*.py[cod]

# Local data
data/
*.log

# Secrets (do not add real creds here)
*.cfg
.env
"@ | Set-Content -Encoding UTF8 "$ROOT\.gitignore"

# --- config files ---
@"
# default.toml (public, no secrets)
resolution = "MINUTE_5"
max_candles = 150
warmup_bars = 20
risk_per_trade_gbp = 25.0
risk_reward = 2.0
log_csv = "data/logs/trade_log.csv"

[min_signal_conf]
rsi_buy_min = 55
rsi_sell_max = 45

[sentiment]
enabled = true
model = "gpt-4o-mini"
min_score = 0.15
timeout_s = 20
explain_in_log = true

[risk_guards]
count_dry_as_trade = true
max_trades_per_run = 3
max_concurrent_positions = 1
daily_loss_limit_gbp = 50.0

[[watchlist]]
name = "US 500 £1"
epic = "IX.D.SPTRD.IFS.IP"
stop_points = 30

[[watchlist]]
name = "Germany 40 £1"
epic = "IX.D.DAX.IFS.IP"
stop_points = 40
"@ | Set-Content -Encoding UTF8 "$ROOT\config\default.toml"

@"
# logging.toml — tweak as needed
[handlers.console]
class = "logging.StreamHandler"
level = "INFO"
formatter = "simple"

[formatters.simple]
format = "%(asctime)s %(levelname)s %(name)s: %(message)s"

[root]
level = "INFO"
handlers = ["console"]
"@ | Set-Content -Encoding UTF8 "$ROOT\config\logging.toml"

@"
# Shape of secrets (no values)
[ig]
acc_type = "DEMO"     # DEMO or LIVE
api_key  = "YOUR_KEY"
username = "YOUR_USERNAME"
password = "YOUR_PASSWORD"

[openai]
api_key  = "YOUR_OPENAI_KEY"
"@ | Set-Content -Encoding UTF8 "$ROOT\config\credentials.example.toml"

@"
[[watchlist]]
name = "US 500 £1"
epic = "IX.D.SPTRD.IFS.IP"
stop_points = 30
"@ | Set-Content -Encoding UTF8 "$ROOT\config\watchlist.example.toml"

# --- src packages: tiny placeholders ---

# app/
@"
__all__ = []
"@ | Set-Content -Encoding UTF8 "$ROOT\src\app\__init__.py"

@"
import argparse
from .run_once import run_once

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)

    once = sub.add_parser('run-once')
    once.add_argument('--config', default='config/default.toml')
    once.add_argument('--live', action='store_true')

    args = ap.parse_args()
    if args.cmd == 'run-once':
        run_once(args.config, args.live)

if __name__ == '__main__':
    main()
"@ | Set-Content -Encoding UTF8 "$ROOT\src\app\cli.py"

@"
def run_once(cfg_path: str, live: bool):
    print(f\"[V2] run_once -> config={cfg_path} live={live}\")
    # TODO: wire brokers/ig.client -> signals -> sentiment -> risk -> io.logs
"@ | Set-Content -Encoding UTF8 "$ROOT\src\app\run_once.py"

@"
__version__ = '0.0.1'
"@ | Set-Content -Encoding UTF8 "$ROOT\src\app\version.py"

# brokers/
@"
from dataclasses import dataclass
from typing import List

@dataclass
class Candle:
    time: str; open: float; high: float; low: float; close: float; volume: float = 0.0

class BrokerClient:
    def prices(self, epic: str, resolution: str, max_points: int) -> List[Candle]:
        raise NotImplementedError
    def place_order(self, epic: str, direction: str, size: float, stop_dist: float, limit_dist: float, currency: str, live: bool) -> dict:
        raise NotImplementedError
"@ | Set-Content -Encoding UTF8 "$ROOT\src\brokers\base.py"

@"
# thin IG wrappers go here (auth/session/requests)
# def login(...): ...
# def markets_by_epic(...): ...
# def prices(...): ...
# def place_order(...): ...
"@ | Set-Content -Encoding UTF8 "$ROOT\src\brokers\ig\client.py"
@"" | Set-Content -Encoding UTF8 "$ROOT\src\brokers\ig\__init__.py"

# signals/
@"
import pandas as pd

def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=n).mean()

def rsi(s: pd.Series, n: int = 14) -> pd.Series:
    d = s.diff()
    up = d.clip(lower=0).rolling(n, min_periods=n).mean()
    dn = (-d.clip(upper=0)).rolling(n, min_periods=n).mean()
    rs = up / dn
    return 100 - (100 / (1 + rs))
"@ | Set-Content -Encoding UTF8 "$ROOT\src\signals\indicators.py"

@"
def simple_signal(close: float, sma20: float, rsi14: float, rsi_buy_min=55, rsi_sell_max=45) -> str:
    if sma20 is None or rsi14 is None: return 'HOLD'
    if close > sma20 and rsi14 >= rsi_buy_min: return 'BUY'
    if close < sma20 and rsi14 <= rsi_sell_max: return 'SELL'
    return 'HOLD'
"@ | Set-Content -Encoding UTF8 "$ROOT\src\signals\strategies.py"

# sentiment/
@"
def get_sentiment(label_hint: str, close: float, sma20: float, rsi14: float) -> dict:
    # placeholder
    return {'label': 'neutral', 'score': 0.5, 'reason': 'placeholder'}
"@ | Set-Content -Encoding UTF8 "$ROOT\src\sentiment\client.py"

@"
def gate(sig: str, score: float, min_score: float = 0.15) -> bool:
    return sig in ('BUY','SELL') and score >= min_score
"@ | Set-Content -Encoding UTF8 "$ROOT\src\sentiment\gate.py"

# risk/
@"
def guard_preflight(max_trades_per_run: int, trades_so_far: int) -> bool:
    return trades_so_far < max_trades_per_run

def guard_postsize(eff_risk_gbp: float, daily_budget_gbp: float) -> bool:
    return eff_risk_gbp <= daily_budget_gbp
"@ | Set-Content -Encoding UTF8 "$ROOT\src\risk\guards.py"

@"
def size_order(risk_gbp: float, stop_pts: float, value_per_point: float) -> float:
    return max(risk_gbp / max(stop_pts*value_per_point, 1e-9), 0.0)
"@ | Set-Content -Encoding UTF8 "$ROOT\src\risk\sizing.py"

# io/
@"
import csv, os

def ensure(path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not os.path.exists(path):
        with open(path, 'w', newline='', encoding='utf-8') as f:
            csv.DictWriter(f, fieldnames=['ts','event','data']).writeheader()

def write(path: str, row: dict):
    ensure(path)
    with open(path, 'a', newline='', encoding='utf-8') as f:
        csv.DictWriter(f, fieldnames=['ts','event','data']).writerow(row)
"@ | Set-Content -Encoding UTF8 "$ROOT\src\io\logs.py"

# utils/
@"
from datetime import datetime, timezone
def now_utc_iso(): return datetime.now(timezone.utc).isoformat(timespec='seconds')+'Z'
"@ | Set-Content -Encoding UTF8 "$ROOT\src\utils\time.py"

# tests (stub)
@"
def test_placeholder():
    assert True
"@ | Set-Content -Encoding UTF8 "$ROOT\tests\test_placeholder.py"

Write-Host "Scaffold complete at $ROOT"
