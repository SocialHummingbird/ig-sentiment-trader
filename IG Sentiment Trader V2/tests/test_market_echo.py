import json
import subprocess
import sys


def test_market_echo_json():
    out = subprocess.check_output(
        [sys.executable, "-m", "src.app.cli", "market", "--epic", "TEST.EPIC"]
    )
    data = json.loads(out.decode().strip())
    assert data == {"stage": "ok", "epic": "TEST.EPIC"}
