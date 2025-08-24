import subprocess
import sys


def test_cli_help():
    subprocess.check_call([sys.executable, "-m", "src.app.cli", "--help"])
