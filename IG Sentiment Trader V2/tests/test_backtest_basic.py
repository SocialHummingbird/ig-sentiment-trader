from __future__ import annotations
from pathlib import Path
import csv
import subprocess
import sys


def _write_demo_csv(p: Path):
    rows = [
        ("2025-08-01 09:00", "100", "0.00"),
        ("2025-08-01 09:05", "101", "0.20"),
        ("2025-08-01 09:10", "102", "0.25"),
        ("2025-08-01 09:15", "101", "0.05"),
        ("2025-08-01 09:20", "103", "0.30"),
        ("2025-08-01 09:25", "104", "0.10"),
        ("2025-08-01 09:30", "103", "-0.20"),
        ("2025-08-01 09:35", "102", "-0.25"),
        ("2025-08-01 09:40", "101", "-0.15"),
        ("2025-08-01 09:45", "100", "-0.10"),
    ]
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "close", "sentiment"])
        w.writerows(rows)


def test_backtest_cli_runs(tmp_path: Path):
    inp = tmp_path / "px.csv"
    out = tmp_path / "eq.csv"
    _write_demo_csv(inp)
    cmd = [
        sys.executable,
        "-m",
        "src.app.cli",
        "backtest",
        "--csv",
        str(inp),
        "--out",
        str(out),
        "--json",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    assert out.exists()
    assert '"equity_end"' in res.stdout
