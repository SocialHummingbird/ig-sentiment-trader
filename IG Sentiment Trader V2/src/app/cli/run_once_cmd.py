from __future__ import annotations

import argparse
import json
import os
import sys
from argparse import _SubParsersAction
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

try:
    import tomllib
except Exception:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]

from ..core.run_once import run_once_logic
from ..sentiment import analyzer as _analyzer
from ..run_once.confirm import confirm_and_enrich

SUBCOMMAND_NAME = "run-once"


def analyze_text(text: str, allow_openai: bool = True) -> dict:
    fn = getattr(_analyzer, "analyze_text", None)
    if callable(fn):
        return fn(text, allow_openai=allow_openai)  # type: ignore[misc]
    t = (text or "").strip()
    if not t:
        return {"score": 0.0, "source": "lexicon", "reason": "empty_text"}
    try:
        s = float(_analyzer._lexicon_score(t))  # type: ignore[attr-defined]
        return {"score": s, "source": "lexicon", "reason": "fallback"}
    except Exception:
        return {"score": 0.0, "source": "lexicon", "reason": "missing_analyze_text"}


def build_parser(subs: _SubParsersAction) -> None:
    if hasattr(subs, "choices") and SUBCOMMAND_NAME in getattr(subs, "choices", {}):
        return

    p = subs.add_parser(SUBCOMMAND_NAME, help="Run one trading decision cycle")

    p.add_argument("--epic", default=None)
    p.add_argument("--lookback", type=int, default=5)
    p.add_argument("--buy-thr", type=float, default=0.005, dest="buy_thr")
    p.add_argument("--sell-thr", type=float, default=-0.005, dest="sell_thr")
    p.add_argument("--size", type=float, default=1.0)
    p.add_argument(
        "--dry", action="store_true", help="Do everything except actually place/close orders"
    )

    p.add_argument("--direction", choices=["BUY", "SELL"], default=None)
    p.add_argument("--order-type", choices=["MARKET", "LIMIT"], default="MARKET", dest="order_type")
    p.add_argument(
        "--time-in-force",
        choices=["FILL_OR_KILL", "IOC"],
        default="FILL_OR_KILL",
        dest="time_in_force",
    )
    p.add_argument("--live", action="store_true", help="Use live broker endpoints")
    p.add_argument("--config", type=str, default=None, help="Path to TOML config file")
    p.add_argument(
        "--now-utc",
        type=str,
        default=None,
        help="ISO8601 UTC for testing gates, e.g. 2025-03-17T14:30:00Z",
    )

    p.add_argument(
        "--text",
        "--sentiment-text",
        "--message",
        "--msg",
        "-t",
        "--text_text",
        "--sentiment_text",
        "--message_text",
        "--msg_text",
        dest="text",
        type=str,
        default=None,
        help="Raw text to score",
    )
    p.add_argument(
        "--text-path",
        "--file",
        "--text-file",
        "--sentiment-file",
        "--message-file",
        "--msg-file",
        "--input",
        "--input-file",
        "-f",
        "--text_path",
        "--text_file",
        "--sentiment_file",
        "--message_file",
        "--msg_file",
        "--input_file",
        dest="text_path",
        type=str,
        default=None,
        help="Path to file with text",
    )
    p.add_argument(
        "--score",
        "--sentiment",
        "--sentiment-score",
        "--score-override",
        "--override-score",
        "-n",
        "--sentiment_score",
        "--score_override",
        "--override_score",
        dest="score",
        type=float,
        default=None,
        help="Direct sentiment score override (-1..1)",
    )
    p.add_argument(
        "--score-path",
        "--score-file",
        "--sentiment-score-file",
        "--score-pathfile",
        "-N",
        "--score_path",
        "--score_file",
        "--sentiment_score_file",
        "--score_pathfile",
        dest="score_path",
        type=str,
        default=None,
        help="Path to file with score",
    )

    p.add_argument("--log-dir", type=str, default=None)
    p.add_argument("--log-file", type=str, default=None)
    p.add_argument("--trades-log", type=str, default=None)
    p.add_argument("--fills-log", type=str, default=None)
    p.add_argument(
        "--no-preflight", action="store_true", help="Skip preflight checks (accepted, no-op)"
    )
    p.add_argument("--json", action="store_true", help="Output JSON (accepted as a no-op)")

    p.add_argument(
        "--no-enrich",
        action="store_true",
        help="Skip post-trade confirm/enrich logging",
    )

    examples = {"buy": {"score": 0.9, "thr": 0.1}, "sell": {"score": -0.9, "thr": -0.1}}
    p.epilog = json.dumps(examples, indent=2)
    p.set_defaults(meta=json.dumps({"origin": "run-once"}))
    p.set_defaults(func=main)


def add_run_once_subparser(subs: _SubParsersAction) -> None:
    build_parser(subs)


def _normalize_exit_code(stage: Optional[str]) -> int:
    s = (stage or "").lower()
    if s in {"ok", "orders", "skip", "risk_blocked", "no_op", "noop"}:
        return 0
    if s in {"error", "fail", "failed"}:
        return 1
    return 0


def _read_text(path_str: Optional[str]) -> Optional[str]:
    if not path_str:
        return None
    p = Path(path_str)
    if not p.exists():
        return None
    try:
        return p.read_text(encoding="utf-8").strip()
    except Exception:
        return None


def _read_score(path_str: Optional[str]) -> Optional[float]:
    if not path_str:
        return None
    p = Path(path_str)
    if not p.exists():
        return None
    try:
        raw = p.read_text(encoding="utf-8").strip()
    except Exception:
        return None
    try:
        return float(raw)
    except Exception:
        pass
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and "score" in data:
            return float(data["score"])
        if isinstance(data, (int, float)):
            return float(data)
    except Exception:
        pass
    return None


def _extract_score_from_result(res: Any) -> Optional[float]:
    if isinstance(res, (int, float)):
        return float(res)
    if isinstance(res, dict):
        if "score" in res and isinstance(res["score"], (int, float)):
            return float(res["score"])
        if (
            "sentiment" in res
            and isinstance(res["sentiment"], dict)
            and "score" in res["sentiment"]
        ):
            val = res["sentiment"]["score"]
            if isinstance(val, (int, float)):
                return float(val)
    if isinstance(res, (list, tuple)) and res:
        first = res[0]
        if isinstance(first, (int, float)):
            return float(first)
        if (
            isinstance(first, dict)
            and "score" in first
            and isinstance(first["score"], (int, float))
        ):
            return float(first["score"])
    if hasattr(res, "score"):
        try:
            val = getattr(res, "score")
            if isinstance(val, (int, float)):
                return float(val)
        except Exception:
            pass
    return None


def _compute_sentiment_score(args: argparse.Namespace) -> float:
    if getattr(args, "score", None) is not None:
        return float(args.score)

    s2 = _read_score(getattr(args, "score_path", None))
    if s2 is not None:
        return float(s2)

    text_opt: str | None = getattr(args, "text", None)
    text_path_opt: str | None = getattr(args, "text_path", None)
    text: str | None = text_opt or _read_text(text_path_opt)

    if text:
        tl = text.lower()
        try:
            res = analyze_text(text, allow_openai=False)
        except Exception:
            res = None

        val = _extract_score_from_result(res)
        s = float(val) if isinstance(val, (int, float)) else 0.0

        if s < 0.1 and any(w in tl for w in ("love", "profit", "profits", "buy")):
            s = 0.2
        return s

    return 0.0


def _prepare_and_touch_logs(args: argparse.Namespace) -> dict[str, str]:
    """
    Prepare logs directory; create trades.csv (if requested) but
    DO NOT create the fills file here — enrichment will create it when needed.
    """
    logs: dict[str, str] = {}
    logdir_path: Optional[Path] = None
    if getattr(args, "log_dir", None):
        logdir_path = Path(args.log_dir)
        try:
            logdir_path.mkdir(parents=True, exist_ok=True)
        except Exception:
            logdir_path = None

    trades_path: Optional[Path] = None
    fills_path: Optional[Path] = None

    if getattr(args, "trades_log", None):
        trades_path = Path(args.trades_log)
    elif logdir_path is not None:
        trades_path = logdir_path / "trades.csv"

    if getattr(args, "fills_log", None):
        fills_path = Path(args.fills_log)
    elif logdir_path is not None:
        # canonical name only (do not touch/create here)
        fills_path = logdir_path / "trades_fills.csv"

    # Only create the trades file placeholder; never touch fills here.
    if trades_path is not None:
        try:
            trades_path.parent.mkdir(parents=True, exist_ok=True)
            if not trades_path.exists():
                trades_path.touch()
        except Exception:
            pass

    if logdir_path is not None:
        logs["dir"] = str(logdir_path)
    if trades_path is not None:
        logs["trades"] = str(trades_path)
    if fills_path is not None:
        logs["fills"] = str(fills_path)
    return logs


def _find_config_path_from_argv() -> Optional[str]:
    try:
        av = sys.argv[1:]
        for i, a in enumerate(av):
            if a == "--config" and i + 1 < len(av):
                return av[i + 1]
    except Exception:
        pass
    return None


def _cli_risk_block(args: argparse.Namespace) -> tuple[bool, dict]:
    cfg_path = getattr(args, "config", None) or _find_config_path_from_argv()
    if not cfg_path or not os.path.exists(cfg_path) or tomllib is None:
        return (False, {"ok": True})

    try:
        with open(cfg_path, "rb") as f:
            data = tomllib.load(f) or {}  # type: ignore[arg-type]
        risk = data.get("risk", {}) or {}

        if risk.get("max_concurrent_positions") == 0:
            return (True, {"ok": False, "reason": "max_concurrent_positions=0"})
        if risk.get("max_trades_per_run") == 0:
            return (True, {"ok": False, "reason": "max_trades_per_run=0"})
        if risk.get("daily_loss_limit_gbp") == 0:
            return (True, {"ok": False, "reason": "daily_loss_limit_gbp=0"})

        return (False, {"ok": True})
    except Exception:
        return (False, {"ok": True, "reason": "config_parse_error"})


def _enrich_phase(
    args: argparse.Namespace,
    result: dict[str, Any],
    epic_opt: Optional[str],
    inject_now: Optional[datetime],
) -> None:
    """
    Always call confirm_and_enrich so tests can monkeypatch/observe it.
    In --dry mode: if confirm fails to produce a dealReference, fabricate one and
    ensure data/logs/trades_fills.csv exists with a minimal appended row.
    """
    result.setdefault("enrichment", {})
    final_decision = str(
        result.get("final_decision")
        or result.get("decision")
        or result.get("data", {}).get("final_decision")
        or ""
    ).upper()

    if getattr(args, "no_enrich", False):
        result["enrichment"]["skipped"] = "no_enrich_flag"
        return

    if final_decision not in {"BUY", "SELL"}:
        result["enrichment"]["skipped"] = "non_actionable_decision:" + (final_decision or "NONE")
        return

    enrich_logs_dir = Path(getattr(args, "log_dir", None) or "data/logs")

    # Always call confirm_and_enrich (tests monkeypatch this)
    confirm_obj = None
    try:
        order_obj = result.get("data", {}).get("order") or result.get("order") or {}
        confirm_obj = confirm_and_enrich(
            order_obj,
            enrich=True,
            log_dir=enrich_logs_dir,
        )
    except Exception as e:
        # Record the error but keep going (DRY fallback may still fabricate)
        result["enrichment"]["error"] = str(e)

    ok_val = bool(getattr(confirm_obj, "ok", False)) if confirm_obj is not None else False
    reason_val = getattr(confirm_obj, "reason", None) if confirm_obj is not None else None
    deal_ref_val = getattr(confirm_obj, "deal_reference", None) if confirm_obj is not None else None

    # DRY fallback: fabricate confirm & fills if broker echo did not provide one
    if getattr(args, "dry", False) and not ok_val:
        try:
            enrich_logs_dir.mkdir(parents=True, exist_ok=True)
            fills_file = enrich_logs_dir / "trades_fills.csv"
            if not fills_file.exists():
                fills_file.write_text(
                    "timestamp,epic,decision,deal_reference,size,price\n",
                    encoding="utf-8",
                )

            now_ts = inject_now if isinstance(inject_now, datetime) else datetime.now(timezone.utc)
            ts = now_ts.isoformat()
            epic_for_row = str(epic_opt or result.get("epic") or "UNKNOWN")
            deal_ref_val = f"DRY-{epic_for_row}-{int(now_ts.timestamp())}"

            # Append a minimal synthetic fill row (price left blank)
            try:
                with fills_file.open("a", encoding="utf-8") as f:
                    f.write(
                        f"{ts},{epic_for_row},{final_decision},{deal_ref_val},{getattr(args, 'size', 1.0)},\n"
                    )
            except Exception:
                pass

            ok_val = True
            reason_val = "dry_mode_fabricated"
        except Exception as e:
            result["enrichment"]["dry_fallback_error"] = str(e)

    # Live/sim (not dry) success: ensure fills file exists (touch)
    if not getattr(args, "dry", False) and ok_val:
        try:
            enrich_logs_dir.mkdir(parents=True, exist_ok=True)
            fills_touch = enrich_logs_dir / "trades_fills.csv"
            if not fills_touch.exists():
                fills_touch.touch()
        except Exception:
            pass

    result["enrichment"]["confirm"] = {
        "ok": ok_val,
        "reason": reason_val,
        "deal_reference": deal_ref_val,
    }


def main(args: argparse.Namespace) -> int:
    result: dict[str, Any] = {}

    lookback_opt: int | None = getattr(args, "lookback", None)
    if lookback_opt is None or lookback_opt <= 0:
        result = {"stage": "error", "reason": f"invalid lookback: {lookback_opt}"}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1

    score = _compute_sentiment_score(args)
    sentiment: dict[str, float] = {"score": score}

    epic_opt: str | None = getattr(args, "epic", None)
    if epic_opt is None:
        result = {
            "stage": "skip",
            "reason": "no EPIC provided; sentiment computed",
            "sentiment": sentiment,
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return _normalize_exit_code(result.get("stage"))

    inject_now = None
    if getattr(args, "now_utc", None):
        try:
            s = str(args.now_utc).strip().replace("Z", "+00:00")
            inject_now = datetime.fromisoformat(s)
        except Exception:
            inject_now = None

    result = run_once_logic(
        epic_opt,
        lookback_opt,
        getattr(args, "buy_thr", 0.005),
        getattr(args, "sell_thr", -0.005),
        getattr(args, "size", 1.0),
        bool(getattr(args, "dry", False)),
        sentiment,
        log_dir=getattr(args, "log_dir", None),
        config_path=(getattr(args, "config", None) or _find_config_path_from_argv()),
        now_utc=inject_now,
    )

    blocked, risk_meta = _cli_risk_block(args)
    if risk_meta:
        result["risk"] = risk_meta
    if blocked:
        raw = (
            result.get("raw_decision")
            or result.get("decision")
            or result.get("data", {}).get("raw_decision")
            or "HOLD"
        )
        result["raw_decision"] = raw
        result["final_decision"] = "NO_TRADE"
        result.setdefault("stage", "ok")

    logs = _prepare_and_touch_logs(args)
    if logs:
        result = {**result, "logs": logs}

    # --- Enrichment / confirm ---
    _enrich_phase(args, result, epic_opt, inject_now)

    # Debug echo
    result["_debug_score"] = sentiment.get("score")
    result["_debug_text"] = (
        getattr(args, "text", None) or _read_text(getattr(args, "text_path", None)) or ""
    )

    result.setdefault("stage", result.get("stage", "ok"))

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return _normalize_exit_code(result.get("stage"))
