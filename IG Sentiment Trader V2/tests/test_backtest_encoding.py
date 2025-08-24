from __future__ import annotations
from pathlib import Path
import subprocess
import sys


def test_backtest_cli_handles_utf16(tmp_path: Path):
    csv_path = tmp_path / "utf16.csv"
    # Write a UTF-16LE BOM file (simulating Excel "Unicode Text")
    data = "timestamp,close,sentiment\r\n2025-08-01 09:00,100,0.0\r\n2025-08-01 09:05,101,0.2\r\n"
    csv_path.write_text(data, encoding="utf-16")
    out = tmp_path / "eq.csv"
    cmd = [
        sys.executable,
        "-m",
        "src.app.cli",
        "backtest",
        "--csv",
        str(csv_path),
        "--out",
        str(out),
        "--json",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    assert out.exists()
    assert '"equity_end"' in res.stdout
