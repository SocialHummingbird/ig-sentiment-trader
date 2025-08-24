import json
import subprocess
import sys


def test_run_once_ok():
    out = subprocess.check_output(
        [
            sys.executable,
            "-m",
            "src.app.cli",
            "run-once",
            "--epic",
            "IX.D.SPTRD.IFS.IP",
            "--lookback",
            "5",
            "--buy-thr",
            "0.01",
            "--sell-thr",
            "-0.02",
            "--dry",
        ]
    )
    data = json.loads(out.decode().strip())
    assert data["stage"] == "ok"
    assert data["epic"] == "IX.D.SPTRD.IFS.IP"
    assert data["lookback"] == 5
    assert data["thresholds"] == {"buy": 0.01, "sell": -0.02}
    assert data["dry"] is True


def test_run_once_bad_lookback():
    rc = subprocess.call(
        [sys.executable, "-m", "src.app.cli", "run-once", "--epic", "X", "--lookback", "0"]
    )
    assert rc != 0
