import json
import subprocess
import sys


def test_diag_json_and_exitcode():
    out = subprocess.check_output([sys.executable, "-m", "src.app.cli", "diag"])
    data = json.loads(out.decode().strip())
    assert data["stage"] == "ok"
    assert "ig" in data["diag"] and "openai" in data["diag"]
    # With your keys present, exit code should be 0
    rc = subprocess.call([sys.executable, "-m", "src.app.cli", "diag"])
    assert rc == 0
