from pathlib import Path
import tomllib


def load_toml(path: str | Path) -> dict:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"TOML file not found: {p}")
    with p.open("rb") as f:
        return tomllib.load(f)
