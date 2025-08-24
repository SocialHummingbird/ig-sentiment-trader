import subprocess
import sys
import textwrap
from pathlib import Path


def _write(tmp: Path, name: str, body: str) -> Path:
    p = tmp / name
    p.write_text(textwrap.dedent(body), encoding="utf-8")
    return p


def test_config_validate_ok(tmp_path: Path):
    cfg = _write(
        tmp_path,
        "ok.toml",
        """
        [strategy]
        lookback = 5
        [thresholds]
        buy = 0.01
        sell = -0.01
    """,
    )
    rc = subprocess.call(
        [sys.executable, "-m", "src.app.cli", "config-validate", "--config", str(cfg)]
    )
    assert rc == 0


def test_config_validate_bad(tmp_path: Path):
    cfg = _write(
        tmp_path,
        "bad.toml",
        """
        [strategy]
        lookback = 0
        [thresholds]
        buy = "x"
        sell = -0.01
    """,
    )
    rc = subprocess.call(
        [sys.executable, "-m", "src.app.cli", "config-validate", "--config", str(cfg)]
    )
    assert rc != 0
