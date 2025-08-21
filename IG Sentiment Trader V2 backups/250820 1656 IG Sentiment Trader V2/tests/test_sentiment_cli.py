import json
import sys
import subprocess
from pathlib import Path


def _run(args):
    return subprocess.check_output([sys.executable, "-m", "src.app.cli", *args]).decode("utf-8")


def test_sentiment_text_positive():
    out = _run(["sentiment", "--text", "I love great profits and a strong bullish rally"])
    data = json.loads(out)
    assert data["stage"] == "ok"
    assert -1.0 <= data["score"] <= 1.0
    assert data["score"] > 0
    assert data["magnitude"] >= 1
    assert data["positives"] >= 1


def test_sentiment_text_negative():
    out = _run(["sentiment", "--text", "This is terrible: awful drop, red day and big losses"])
    data = json.loads(out)
    assert data["stage"] == "ok"
    assert -1.0 <= data["score"] <= 1.0
    assert data["score"] < 0
    assert data["negatives"] >= 1


def test_sentiment_file_negative(tmp_path: Path):
    p = tmp_path / "msg.txt"
    p.write_text("Hate the bear market, such a plunge", encoding="utf-8")
    out = _run(["sentiment", "--file", str(p)])
    data = json.loads(out)
    assert data["stage"] == "ok"
    assert data["score"] < 0
    assert data["magnitude"] >= 1


def test_sentiment_validation_error_missing():
    # Neither --text nor --file -> non-zero return code
    rc = subprocess.call([sys.executable, "-m", "src.app.cli", "sentiment"])
    assert rc != 0
