import subprocess
import sys
import json


def test_diag_json_ok():
    result = subprocess.run(
        [sys.executable, "-m", "src.app.cli", "diag"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert data["stage"] == "ok"
    assert "ig" in data["diag"]
    assert "openai" in data["diag"]
