import sys
import types
import subprocess
import runpy
import json
import time
import ast
from pathlib import Path


def _run_script(argv, monkeypatch, fake_run):
    """
    Execute scripts/install_scheduler.py as __main__ with argv,
    monkeypatching subprocess.run. Swallow SystemExit and return the code.
    """
    if fake_run is not None:
        monkeypatch.setattr(subprocess, "run", fake_run)

    old_argv = sys.argv[:]
    try:
        sys.argv = ["scripts/install_scheduler.py"] + argv
        try:
            runpy.run_path("scripts/install_scheduler.py", run_name="__main__")
            return 0
        except SystemExit as e:
            return e.code if isinstance(e.code, int) else 0
    finally:
        sys.argv = old_argv


def test_recreate_invokes_delete_and_create(monkeypatch):
    calls = []

    def fake_run(cmd, check=False, **kwargs):
        calls.append(cmd)
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    code = _run_script(["recreate"], monkeypatch, fake_run)
    assert code == 0

    flat = [" ".join(c) for c in calls]
    assert any(
        "schtasks" in x and "/Delete" in x and "IG_Sentiment_Trader_RunLoop" in x for x in flat
    )
    assert any(
        "schtasks" in x and "/Create" in x and "IG_Sentiment_Trader_RunLoop" in x for x in flat
    )


def test_query_emits_output(monkeypatch, capsys):
    sample = (
        "TaskName: \\IG_Sentiment_Trader_RunLoop\n"
        "Next Run Time: 19/08/2025 09:00:00\n"
        "Status: Ready\n"
        "Repeat: Every: 0 Hour(s), 5 Minute(s)\n"
    )

    def fake_run(cmd, check=False, **kwargs):
        if "/Query" in cmd:
            return types.SimpleNamespace(returncode=0, stdout=sample, stderr="")
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    code = _run_script(["query"], monkeypatch, fake_run)
    assert code == 0
    out = capsys.readouterr().out
    assert "Next Run Time:" in out
    assert "Repeat:" in out


def test_run_wait_prints_tail(monkeypatch, capsys):
    """
    The script’s run_wait() watches data/logs/run_loop_YYYY-MM-DD.log for mtime increase,
    then prints:
        \n[ok] log updated: <path>
        ['{...}', '{...}', ...]   # Python list literal of recent lines
    We append to THAT SAME file via the fake schtasks /Run call, and bump mtime to ensure detection.
    """
    # Compute the exact log file path the script uses
    today = time.strftime("%Y-%m-%d")
    log_dir = Path("data/logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    logf = log_dir / f"run_loop_{today}.log"

    # Seed with one line
    logf.write_text('{"stage":"ok","final_decision":"NO_TRADE"}\n', encoding="utf-8")

    def fake_run(cmd, check=False, **kwargs):
        # This fake is used when run_wait triggers `schtasks /Run`
        with logf.open("a", encoding="utf-8") as f:
            f.write(
                '{"stage":"ok","final_decision":"NO_TRADE",'
                '"enrichment":{"confirm":{"ok":false,"reason":"no_deal_reference"}}}\n'
            )
        # Ensure filesystem timestamp advances
        now = time.time() + 2
        Path.touch(logf)  # touch still uses current time; we force below
        import os

        os.utime(logf, (now, now))
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    # Give the script up to 5 seconds to notice the change
    code = _run_script(["run_wait", "5"], monkeypatch, fake_run)
    assert code == 0

    # The script prefixes with a newline before the ok/warn marker
    lines = [ln for ln in capsys.readouterr().out.splitlines() if ln.strip()]

    # First non-empty line should be the status
    assert lines[0].startswith("[ok] log updated:"), f"Unexpected first line: {lines[0]!r}"

    # Second line is a Python list literal of the last lines in the log file
    # Convert it back to a list and pick the last JSON line
    tail_list = ast.literal_eval(lines[1])
    assert isinstance(tail_list, list) and len(tail_list) >= 1
    last_json_line = tail_list[-1]
    obj = json.loads(last_json_line)
    assert obj["final_decision"] == "NO_TRADE"
    assert "enrichment" in obj
