from __future__ import annotations
from dataclasses import dataclass
from typing import Sequence, List
import time
import json


@dataclass
class OpenAIConfig:
    api_key: str
    org: str | None
    model: str = "gpt-4o-mini"
    timeout_s: float = 10.0
    max_retries: int = 3
    system: str = (
        "You are a sentiment rater. "
        "Return only a JSON array of numbers in [-1,1] mapping to the inputs."
    )


class OpenAIScorer:
    def __init__(self, cfg: OpenAIConfig):
        from openai import OpenAI  # uses installed package

        self._client = OpenAI(api_key=cfg.api_key, organization=cfg.org or None)
        self._cfg = cfg

    def score(self, texts: Sequence[str]) -> List[float]:
        if not texts:
            return []
        prompt = (
            "Rate each item for market sentiment where -1 is very bearish, "
            "0 is neutral, +1 is very bullish. Output ONLY a JSON array of floats.\n\n"
            + json.dumps(list(texts), ensure_ascii=False)
        )
        backoff = 0.8
        for attempt in range(1, self._cfg.max_retries + 1):
            try:
                rsp = self._client.chat.completions.create(
                    model=self._cfg.model,
                    temperature=0,
                    messages=[
                        {"role": "system", "content": self._cfg.system},
                        {"role": "user", "content": prompt},
                    ],
                    timeout=self._cfg.timeout_s,
                )
                content = rsp.choices[0].message.content.strip()
                scores = json.loads(content)
                # clamp & coerce
                return [max(-1.0, min(1.0, float(x))) for x in scores]
            except Exception:
                if attempt >= self._cfg.max_retries:
                    raise
                time.sleep(backoff)
                backoff *= 1.7
