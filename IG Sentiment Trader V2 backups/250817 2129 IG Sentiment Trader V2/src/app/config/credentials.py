from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

try:
    import tomllib  # py311+
except Exception:  # pragma: no cover
    import tomllib


@dataclass
class CredentialError(Exception):
    reason: str

    def __str__(self) -> str:  # pragma: no cover - cosmetic
        return self.reason


def _candidate_paths(filename: str) -> Iterator[Path]:
    """Return candidate locations for a config file, in preferred order."""
    cwd = Path.cwd()

    # 1) Explicit override via env var (highest priority)
    env_dir = os.getenv("APP_CONFIG_DIR")
    if env_dir:
        yield Path(env_dir) / filename

    # 2) Repo-root config/ (this is what your tests populate)
    yield cwd / "config" / filename

    # 3) Back-compat: top-level credentials/
    yield cwd / "credentials" / filename

    # 4) XDG-ish default in home
    yield Path.home() / ".config" / "ig-sentiment-trader" / filename

    # 5) LAST resort: packaged examples — we *don’t* want these unless nothing else exists
    yield Path(__file__).resolve().parent / filename


def _load_toml_from_candidates(filename: str) -> dict:
    for p in _candidate_paths(filename):
        if p.is_file():
            # Read raw bytes and strip UTF-8 BOM if present (PowerShell often writes BOM).
            raw = p.read_bytes()
            if raw.startswith(b"\xef\xbb\xbf"):
                raw = raw[3:]
            text = raw.decode("utf-8")
            return tomllib.loads(text)
    raise CredentialError(f"{filename} not found in expected locations")



def _require_section(data: dict, section: str, filename: str) -> dict:
    if section not in data:
        raise CredentialError(f"{filename} missing [{section}] section")
    return data[section]


def load_ig_credentials() -> dict:
    """
    Load IG credentials. Expected structure:

    [ig]
    identifier = "..."
    password   = "..."
    api_key    = "..."
    account_id = "..."
    env        = "demo" | "live"
    """
    data = _load_toml_from_candidates("ig.toml")
    ig = _require_section(data, "ig", "ig.toml")

    required = ["identifier", "password", "api_key", "account_id"]
    missing = [k for k in required if not ig.get(k)]
    if missing:
        raise CredentialError(f"ig.toml missing keys: {', '.join(missing)}")

    # default env if absent
    ig.setdefault("env", "demo")
    return ig


def load_openai_credentials() -> dict:
    """
    Load OpenAI credentials. Expected structure:

    [openai]
    api_key = "..."
    env     = "default"
    """
    data = _load_toml_from_candidates("openai.toml")
    oa = _require_section(data, "openai", "openai.toml")

    if not oa.get("api_key"):
        raise CredentialError("openai.toml missing key: api_key")

    oa.setdefault("env", "default")
    return oa
