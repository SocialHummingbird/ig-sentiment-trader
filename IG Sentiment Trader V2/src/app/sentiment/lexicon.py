from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable


_POSITIVE = {
    "good",
    "great",
    "excellent",
    "positive",
    "profit",
    "profits",
    "win",
    "wins",
    "bull",
    "bullish",
    "love",
    "awesome",
    "up",
    "gain",
    "gains",
    "green",
    "beat",
    "surge",
    "rally",
}

_NEGATIVE = {
    "bad",
    "terrible",
    "poor",
    "negative",
    "loss",
    "losses",
    "lose",
    "losing",
    "bear",
    "bearish",
    "hate",
    "awful",
    "down",
    "drop",
    "drops",
    "red",
    "miss",
    "plunge",
    "selloff",
}


_WORD_RE = re.compile(r"[A-Za-z']+")


@dataclass(frozen=True)
class SentimentResult:
    score: float  # normalized sentiment in [-1, 1]
    magnitude: int  # count of matched sentiment terms
    positives: int
    negatives: int


def _tokenize(text: str) -> Iterable[str]:
    for m in _WORD_RE.finditer(text.lower()):
        yield m.group(0)


def score_text(text: str) -> SentimentResult:
    """
    Very small lexicon-based sentiment:
      score = (pos - neg) / (pos + neg)  if (pos+neg)>0 else 0.0
      magnitude = pos + neg
    """
    pos = 0
    neg = 0
    for w in _tokenize(text):
        if w in _POSITIVE:
            pos += 1
        elif w in _NEGATIVE:
            neg += 1

    mag = pos + neg
    score = (pos - neg) / mag if mag > 0 else 0.0
    return SentimentResult(score=round(score, 6), magnitude=mag, positives=pos, negatives=neg)
