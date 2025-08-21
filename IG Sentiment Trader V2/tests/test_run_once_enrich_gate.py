import json
from types import SimpleNamespace
from pathlib import Path

import src.app.cli.run_once_cmd as cmd


def _ns(**k):
    # minimal argv namespace for cmd.main
    return SimpleNamespace(
        epic="IX.D.SPTRD.IFS.IP",
        lookback=5,
        buy_thr=0.10,
        sell_thr=-0.10,
        size=1.0,
        dry=True,
        text=None,
        text_path=None,
        score=None,
        score_path=None,
        direction=None,
        order_type="MARKET",
        time_in_force="FILL_OR_KILL",
        live=False,
        config=None,
        now_utc=None,
        log_dir=None,
        log_file=None,
        trades_log=None,
        fills_log=None,
        no_preflight=False,
        json=False,
        no_enrich=False,
    )


def test_enrich_called_on_actionable_buy(monkeypatch, tmp_path, capsys):
    calls = {"n": 0}

    def fake_confirm_and_enrich(order_obj, *, enrich, log_dir):
        calls["n"] += 1
        # mimic dataclass-ish return obj attributes
        return SimpleNamespace(ok=False, reason="no_deal_reference", deal_reference=None)

    monkeypatch.setattr(cmd, "confirm_and_enrich", fake_confirm_and_enrich)

    args = _ns()
    args.score = 0.95
    args.log_dir = str(tmp_path)

    rc = cmd.main(args)
    out = json.loads(capsys.readouterr().out)

    assert rc == 0
    assert calls["n"] == 1
    assert out["final_decision"] == "BUY"
    assert "confirm" in out["enrichment"]


def test_skips_on_non_actionable(monkeypatch, tmp_path, capsys):
    calls = {"n": 0}
    monkeypatch.setattr(cmd, "confirm_and_enrich",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("should not be called")))

    args = _ns()
    args.score = 0.00               # will yield HOLD/NO_TRADE with thresholds below
    args.buy_thr = 0.60
    args.sell_thr = -0.60
    args.log_dir = str(tmp_path)

    rc = cmd.main(args)
    out = json.loads(capsys.readouterr().out)

    assert rc == 0
    assert calls["n"] == 0
    assert out["final_decision"] in ("NO_TRADE", "HOLD")
    assert out["enrichment"]["skipped"].startswith("non_actionable_decision")


def test_skips_when_no_enrich_flag(monkeypatch, tmp_path, capsys):
    calls = {"n": 0}

    def fake_confirm_and_enrich(*a, **k):
        calls["n"] += 1

    monkeypatch.setattr(cmd, "confirm_and_enrich", fake_confirm_and_enrich)

    args = _ns()
    args.score = 0.95               # actionable
    args.no_enrich = True
    args.log_dir = str(tmp_path)

    rc = cmd.main(args)
    out = json.loads(capsys.readouterr().out)

    assert rc == 0
    assert calls["n"] == 0
    assert out["enrichment"]["skipped"] == "no_enrich_flag"
