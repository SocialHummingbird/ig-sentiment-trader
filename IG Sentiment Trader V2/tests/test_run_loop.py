import json
import subprocess
import sys
from pathlib import Path


def _parse_json_stream(s: str):
    """
    Extract multiple JSON objects from pretty-printed stdout.
    Works by counting braces and yielding when balanced.
    """
    objs = []
    buf = []
    depth = 0
    in_obj = False

    for ch in s:
        if ch == "{":
            depth += 1
            in_obj = True
        if in_obj:
            buf.append(ch)
        if ch == "}":
            depth -= 1
            if depth == 0 and in_obj:
                try:
                    objs.append(json.loads("".join(buf)))
                finally:
                    buf = []
                    in_obj = False
    return objs


def test_run_loop_max_runs(tmp_path: Path):
    # 2 quick dry runs; should emit 2 JSON objects
    cmd = [
        sys.executable,
        "-m",
        "src.app.cli",
        "run-loop",
        "--epic",
        "TEST.EPIC",
        "--lookback",
        "5",
        "--buy-thr",
        "0.005",
        "--sell-thr",
        "-0.005",
        "--score",
        "0.9",
        "--dry",
        "--interval",
        "1",
        "--max-runs",
        "2",
    ]
    out = subprocess.check_output(cmd).decode("utf-8", errors="replace")
    objs = _parse_json_stream(out)

    assert len(objs) == 2
    for o in objs:
        assert o["stage"] == "ok"
        assert o["final_decision"] in ("BUY", "SELL", "NO_TRADE")
        assert "risk" in o and isinstance(o["risk"], dict)


def test_run_loop_stop_on_no_trade(tmp_path: Path):
    # Create a config that forces the CLI risk gate to block
    cfg = tmp_path / "c.toml"
    cfg.write_text("[risk]\nmax_trades_per_run=0\n", encoding="utf-8")

    cmd = [
        sys.executable,
        "-m",
        "src.app.cli",
        "run-loop",
        "--config",
        str(cfg),
        "--epic",
        "TEST.EPIC",
        "--lookback",
        "5",
        "--buy-thr",
        "0.005",
        "--sell-thr",
        "-0.005",
        "--score",
        "0.9",
        "--dry",
        "--interval",
        "1",
        "--stop-on-no-trade",
    ]
    out = subprocess.check_output(cmd).decode("utf-8", errors="replace")
    objs = _parse_json_stream(out)

    # stop-on-no-trade prints a single JSON summary and exits
    assert len(objs) == 1
    o = objs[0]
    assert o["stage"] == "ok"
    assert o["final_decision"] == "NO_TRADE"
    assert "risk" in o and o["risk"].get("ok") is False


def test_run_loop_stop_on_skip(tmp_path: Path):
    """
    Verify the loop stops after a 'skip/NO_TRADE' path.
    It should print the run result + a stop summary.
    """
    cmd = [
        sys.executable,
        "-m",
        "src.app.cli",
        "run-loop",
        "--epic",
        "",  # empty epic → treated as skip
        "--lookback",
        "5",
        "--score",
        "0.0",
        "--interval",
        "0.1",
        "--stop-on-skip",
    ]
    out = subprocess.check_output(cmd).decode("utf-8", errors="replace")
    objs = _parse_json_stream(out)

    # Expect exactly 2 JSON objects: one run + one stop summary
    assert len(objs) == 2

    run_obj, stop_obj = objs
    assert run_obj["stage"] == "ok"
    assert run_obj["final_decision"] == "NO_TRADE"

    assert stop_obj["stage"] == "ok"
    assert stop_obj["final_decision"] == "NO_TRADE"
    assert "reason" in stop_obj and "skip/NO_TRADE" in stop_obj["reason"]
