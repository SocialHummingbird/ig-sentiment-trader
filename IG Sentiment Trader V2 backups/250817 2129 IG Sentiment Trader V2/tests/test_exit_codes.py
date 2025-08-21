import subprocess
import sys
from pathlib import Path


def test_config_validate_bad_exit(tmp_path: Path):
    cfg = tmp_path / "bad.toml"
    cfg.write_text("""
        [strategy]
        lookback = 0
        [thresholds]
        buy = "x"
        sell = -0.01
    """)
    rc = subprocess.call([
        sys.executable, "-m", "src.app.cli",
        "config-validate", "--config", str(cfg)
    ])
    assert rc != 0


def test_run_once_bad_lookback_exit():
    rc = subprocess.call([
        sys.executable, "-m", "src.app.cli", "run-once",
        "--epic", "X", "--lookback", "0"
    ])
    assert rc != 0
