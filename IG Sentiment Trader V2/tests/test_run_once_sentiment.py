import subprocess
import sys
import json


def run_cmd(args):
    result = subprocess.run(
        [sys.executable, "-m", "src.app.cli"] + args, capture_output=True, text=True
    )
    return result.returncode, result.stdout.strip()


def test_text_path():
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
    assert data["decision"].lower() == "buy"


def test_score_path():
    rc, out = run_cmd(
        [
            "run-once",
            "--epic",
            "TEST.EPIC",
            "--lookback",
            "5",
            "--sentiment-score",
            "-0.8",
            "--buy-thr",
            "0.5",
            "--sell-thr",
            "-0.5",
            "--json",
            "--dry",
        ]
    )
    assert rc == 0
    data = json.loads(out)
    assert data["decision"].lower() == "sell"
