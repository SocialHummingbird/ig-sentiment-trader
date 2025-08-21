import subprocess
import sys


def test_ig_login_json_ok():
    rc = subprocess.call([sys.executable, "-m", "src.app.cli", "ig-login", "--json"])
    assert rc == 0


def test_openai_login_json_ok():
    rc = subprocess.call([sys.executable, "-m", "src.app.cli", "openai-login", "--json"])
    assert rc == 0
