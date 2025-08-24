from __future__ import annotations
from argparse import _SubParsersAction, ArgumentParser
import json
from pathlib import Path
from typing import Optional

from ..sentiment.lexicon import score_text


def _load_input(text: Optional[str], file: Optional[str]) -> str:
    if bool(text) == bool(file):
        # Either both provided or neither -> validation error
        raise ValueError("Provide exactly one of --text or --file")

    if text:
        return text

    p = Path(file)  # type: ignore[arg-type]
    if not p.is_file():
        raise ValueError(f"File not found: {p}")
    return p.read_text(encoding="utf-8")


def main_sentiment(args) -> int:
    """Entry point for CLI command 'sentiment'."""
    try:
        content = _load_input(args.text, args.file)
        res = score_text(content)
        payload = {
            "stage": "ok",
            "score": res.score,
            "magnitude": res.magnitude,
            "positives": res.positives,
            "negatives": res.negatives,
        }
        print(json.dumps(payload))
        return 0
    except ValueError as e:
        print(json.dumps({"stage": "error", "reason": str(e)}))
        return 2


def add_sentiment_subparser(subs: _SubParsersAction[ArgumentParser]) -> None:
    """Register the `sentiment` subcommand."""
    p: ArgumentParser = subs.add_parser(
        "sentiment",
        help="Analyze sentiment from text or a file (no network)",
        description="Lexicon-based sentiment: outputs score in [-1,1] and magnitude.",
    )
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--text", type=str, help="Raw text to analyze")
    g.add_argument("--file", type=str, help="Path to a UTF-8 text file")
    p.set_defaults(func=main_sentiment)
