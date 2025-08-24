import subprocess
import sys
import json


def run(args):
    p = subprocess.run(
        [sys.executable, "-m", "src.app.cli", "run-loop"] + args,
        capture_output=True,
        text=True,
        timeout=10,
    )
    return p.returncode, p.stdout


def _parse_json_blocks(text: str):
    """Collect JSON objects from a stream that may pretty-print over many lines."""
    blocks, buf, depth = [], [], 0
    for ch in text:
        if ch == "{":
            depth += 1
        if depth > 0:
            buf.append(ch)
        if ch == "}":
            depth -= 1
            if depth == 0 and buf:
                obj = json.loads("".join(buf))
                blocks.append(obj)
                buf = []
    return blocks


def test_stop_on_skip_no_epic_exits():
    rc, out = run(["--interval", "1", "--jitter", "0", "--stop-on-skip", "--dry", "--json"])
    assert rc == 0
    objs = _parse_json_blocks(out)
    assert len(objs) >= 2
    assert objs[0]["stage"] == "skip"
    assert objs[-1].get("final_decision") == "NO_TRADE"


def test_max_runs_two_iterations():
    rc, out = run(
        [
            "--interval",
            "1",
            "--jitter",
            "0",
            "--max-runs",
            "2",
            "--epic",
            "TEST.EPIC",
            "--dry",
            "--json",
        ]
    )
    assert rc == 0
    objs = _parse_json_blocks(out)
    assert len(objs) == 2  # one JSON per iteration
