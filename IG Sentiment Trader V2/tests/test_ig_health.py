import subprocess
import sys


def test_ig_health_zero_exit():
    # Should exit 0 when credentials/ig.toml has required keys
    rc = subprocess.call([sys.executable, "-m", "src.app.cli", "ig-health"])
    assert rc == 0
