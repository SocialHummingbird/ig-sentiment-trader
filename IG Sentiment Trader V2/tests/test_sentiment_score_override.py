import subprocess
import sys
import json


def run_cmd(args):
    result = subprocess.run(
        [sys.executable, "-m", "src.app.cli"] + args, capture_output=True, text=True
    )
    return result.returncode, result.stdout.strip()


def test_score_override_buy():
    rc, out = run_cmd(
        [
            "run-once",
            "--epic",
            "TEST.EPIC",
            "--lookback",
            "5",
            "--sentiment-score",
            "0.9",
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
    assert data["decision"].lower() == "buy"
