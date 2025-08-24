import subprocess
import sys
import json


def run_cmd(args):
    result = subprocess.run(
        [sys.executable, "-m", "src.app.cli"] + args, capture_output=True, text=True
    )
    return result.returncode, result.stdout.strip()


def test_run_once_with_text_positive():
    rc, out = run_cmd(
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
        ]
    )
    assert rc == 0
    data = json.loads(out)
    assert data["decision"].lower() in ("buy", "hold")


def test_run_once_logs_created(tmp_path):
    logdir = tmp_path / "logs"
    rc, out = run_cmd(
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
            "--log-dir",
            str(logdir),
        ]
    )
    assert rc == 0
    data = json.loads(out)
    assert "logs" in data
    assert (logdir / "trades.csv").exists()
