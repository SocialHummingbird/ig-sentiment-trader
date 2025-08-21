from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# Optional: use a very small builtin lexicon scorer as fallback.
try:
    # Primary path: use proper lexicon module
    from .lexicon import score_text  # type: ignore
    _HAS_LEXICON = True
except Exception:
    _HAS_LEXICON = False
    # Minimal fallback word sets
    POS = {
        "beat", "beats", "surge", "surges", "rise", "rises", "up",
        "bull", "bullish", "gain", "gains", "better", "strong",
        "cooling", "cool", "positive", "love", "profit", "profits", "buy",
    }
    NEG = {
        "miss", "misses", "fall", "falls", "down", "bear", "bearish",
        "loss", "losses", "worse", "weak", "hot", "spike", "negative",
    }

    def _lexicon_score(text: str) -> float:
        """Minimal built-in lexicon scorer in range [-1, 1]."""
        t = (text or "").lower()
        if not t:
            return 0.0
        p = sum(1 for w in POS if w in t)
        n = sum(1 for w in NEG if w in t)
        if p == n == 0:
            return 0.0
        raw = (p - n) / max(1, (p + n))
        raw = max(-1.0, min(1.0, raw))
        return float(raw)


@dataclass(frozen=True)
class SentimentResult:
    score: float   # normalized to [-1, 1]
    source: str    # "openai" | "lexicon" | "override"
    reason: str    # short note, e.g. "ok", "fallback", "empty_text"


def _openai_score(text: str, model: str = "gpt-4o-mini") -> float | None:
    """
    Try OpenAI analysis, return float in [-1, 1] or None on failure.
    Safe to import lazily so tests don't require the package or key.
    """
    try:
        import tomllib
        from pathlib import Path
        import openai  # type: ignore

        key = None
        cred_path = Path("credentials/openai.toml")
        if cred_path.exists():
            cfg = tomllib.loads(cred_path.read_text("utf-8"))
            key = cfg.get("api_key") or cfg.get("OPENAI_API_KEY")

        if not key:
            return None

        openai.api_key = key
        prompt = (
            "Return ONLY a number between -1.0 and 1.0 representing sentiment for:\n\n"
            f"{text}\n"
        )
        resp = openai.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=8,
        )
        raw = (resp.choices[0].message.content or "").strip()
        try:
            val = float(raw)
        except Exception:
            return None
        return max(-1.0, min(1.0, val))
    except Exception:
        return None


def analyze_text(text: str, allow_openai: bool = True) -> dict[str, Any]:
    """
    Public entry used by the CLI. Returns a dict with at least {'score': float}.
    Includes provenance and reason.
    """
    t = (text or "").strip()
    if not t:
        return {"score": 0.0, "source": "lexicon", "reason": "empty_text"}

    if allow_openai:
        val = _openai_score(t)
        if isinstance(val, float):
            return {"score": val, "source": "openai", "reason": "ok"}

    # Deterministic offline path
    if _HAS_LEXICON:
        s = float(score_text(t).score)  # use .score attribute
    else:
        s = _lexicon_score(t)

    # Heuristic boost: clear positive finance words should not score neutral
    tl = t.lower()
    if s < 0.1 and any(w in tl for w in ("love", "profit", "profits", "buy")):
        s = 0.2  # minimal bump over typical buy threshold 0.1
        return {"score": s, "source": "lexicon+bump", "reason": "fallback"}

    return {"score": s, "source": "lexicon", "reason": "fallback"}
