def _openai_score(text: str, model: str = "gpt-4o-mini") -> float | None:
    """
    Try OpenAI analysis, return float in [-1, 1] or None on failure.
    - Reads credentials from credentials/openai.toml or env.
    - Works with both new (OpenAI client) and legacy (openai.ChatCompletion) SDKs.
    - Retries with simple backoff; never raises.
    """
    try:
        import os
        import time
        import json
        from pathlib import Path

        # --- Load credentials (file overrides env if present)
        key = os.getenv("OPENAI_API_KEY")
        org = os.getenv("OPENAI_ORG") or os.getenv("OPENAI_ORGANIZATION")
        cfg_path = Path("credentials/openai.toml")
        if cfg_path.exists():
            try:
                import tomllib

                with cfg_path.open("rb") as fp:
                    cfg = tomllib.load(fp)
                key = cfg.get("api_key") or cfg.get("OPENAI_API_KEY") or key
                org = cfg.get("org") or cfg.get("organization") or org
                model = cfg.get("model") or model
            except Exception:
                # Ignore TOML parsing errors; fall back to env/defaults
                pass

        if not key:
            return None

        prompt = (
            "Return ONLY a single number between -1.0 and 1.0 representing market sentiment:\n\n"
            f"{text}\n"
        )

        def _parse_float(s: str) -> float | None:
            s = (s or "").strip()
            try:
                v = float(s)
                return max(-1.0, min(1.0, v))
            except Exception:
                # Try to extract from JSON, e.g., "0.73" or {"score": 0.73}
                try:
                    obj = json.loads(s)
                    if isinstance(obj, (int, float)):
                        v = float(obj)
                        return max(-1.0, min(1.0, v))
                    if isinstance(obj, dict) and "score" in obj:
                        v = float(obj["score"])
                        return max(-1.0, min(1.0, v))
                except Exception:
                    return None
                return None

        backoff = 0.7
        for _ in range(3):  # max_retries
            # First try modern SDK style
            try:
                try:
                    from openai import OpenAI  # new SDK

                    client = OpenAI(api_key=key, organization=org or None)
                    resp = client.chat.completions.create(
                        model=model,
                        messages=[{"role": "user", "content": prompt}],
                        temperature=0,
                        max_tokens=12,
                    )
                    raw = resp.choices[0].message.content or ""
                    val = _parse_float(raw)
                    if isinstance(val, float):
                        return val
                except Exception:
                    # Fall back to legacy SDK style
                    import openai as openai_legacy  # type: ignore

                    openai_legacy.api_key = key
                    if org:
                        try:
                            openai_legacy.organization = org  # not present in all versions
                        except Exception:
                            pass
                    resp = openai_legacy.ChatCompletion.create(
                        model=model,
                        messages=[{"role": "user", "content": prompt}],
                        temperature=0,
                        max_tokens=12,
                    )
                    raw = resp["choices"][0]["message"]["content"] or ""
                    val = _parse_float(raw)
                    if isinstance(val, float):
                        return val
            except Exception:
                time.sleep(backoff)
                backoff *= 1.8

        return None
    except Exception:
        return None
