# NOTE:
# Fills file creation rules:
#   - The CLI no longer pre-creates any fills file.
#   - trades_fills.csv is created ONLY when confirm/enrich runs and has a deal reference.
#   - With --no-enrich, NO fills file should appear in the specified --log-dir.
# The first test expects fills under the default path (data/logs) because it doesn't
# pass --log-dir; the second test pins --log-dir and verifies no file is created there.


# tests/test_confirm_enrich.py
import json
from pathlib import Path
from subprocess import run, PIPE, STDOUT
import sys


def run_cli(argv):
    proc = run([sys.executable, "-m", "src.app.cli", *argv], stdout=PIPE, stderr=STDOUT, text=True)
    return proc.returncode, proc.stdout


def test_enrich_creates_fills(tmp_path: Path):
    rc, out = run_cli(
        [
            "run-once",
            "--epic",
            "TEST.EPIC",
            "--lookback",
            "5",
            "--text",
            "love profits",
            "--buy-thr",
            "0.1",
            "--sell-thr",
            "-0.1",
            "--json",
            "--dry",
            # allow enrich (default)
        ]
    )
    assert rc == 0
    data = json.loads(out)
    enr = data.get("enrichment", {})
    assert "confirm" in enr
    assert enr["confirm"]["ok"] in (True, False)  # ok path when dealReference present in echo
    # Fills file should exist when ok True
    fills = Path("data/logs/trades_fills.csv")
    assert fills.exists()


def test_no_enrich_flag_skips_writes(tmp_path: Path):
    logdir = tmp_path / "logs"
    rc, out = run_cli(
        [
            "run-once",
            "--epic",
            "TEST.EPIC",
            "--lookback",
            "5",
            "--text",
            "love profits",
            "--buy-thr",
            "0.1",
            "--sell-thr",
            "-0.1",
            "--json",
            "--dry",
            "--no-enrich",
            "--log-dir",
            str(logdir),  # <---- added
        ]
    )
    assert rc == 0
    # No fills file when enrichment disabled
    fills = logdir / "trades_fills.csv"  # <---- updated
    assert not fills.exists()
