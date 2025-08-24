import json
import types
import subprocess


def test_run_wait_appends_log(tmp_path, monkeypatch):
    # point the script at a temp log file
    logf = tmp_path / "run_loop_test.log"
    monkeypatch.setenv("IG_LOG_FILE", str(logf))

    # stub schtasks calls; accept arbitrary kwargs
    def fake_run(cmd, check=False, **kwargs):
        # simulate scheduler "run" having written a JSON object to the log
        logf.write_text(
            json.dumps(
                {
                    "stage": "ok",
                    "decision": "hold",
                    "final_decision": "NO_TRADE",
                    "enrichment": {"confirm": {"ok": False, "reason": "no_deal_reference"}},
                }
            ),
            encoding="utf-8",
        )
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    import scripts.install_scheduler as sched  # import after monkeypatch

    sched.run_wait(0)  # no sleep needed

    data = json.loads(logf.read_text(encoding="utf-8"))
    assert data["final_decision"] == "NO_TRADE"
    assert "enrichment" in data
