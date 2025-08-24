from pathlib import Path

from src.app.run_once import risk as risk_mod


def test_utf8_sig_bom_is_tolerated(tmp_path: Path):
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    trades = logs / "trades.csv"

    # Write a UTF-8-SIG file with header + one BUY row
    content = (
        "\ufefftimestamp,epic,decision,final_decision,score,size,dry\n"
        "2025-08-24T09:00:00Z,EPIC,buy,BUY,0.2,1,False\n"
    )
    trades.write_text(content, encoding="utf-8-sig")

    cfg = tmp_path / "app.toml"
    cfg.write_text(
        f'[logs]\ndir = "{logs.as_posix()}"\n[risk]\nmax_trades_per_day = 1\n', encoding="utf-8"
    )

    res = risk_mod.check_all(str(cfg))
    # With mtd=1 and 1 non-dry actionable row today, we hit the limit
    assert isinstance(res, dict) and res.get("reason") in {"max_trades_per_day", "cooldown"}
