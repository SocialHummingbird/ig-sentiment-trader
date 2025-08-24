# IG Sentiment Trader — Local Issue Tracker (Private)

> Internal-only tracker. Do not publish externally.

## Next (High)
- V2: Risk log remediation
  - Prefer data/logs/trades.csv, fallback to legacy trade_log.csv [read-only].
  - Count actionable only (final_decision ∈ {BUY, SELL}).
  - Respect include_dry_run_in_counts from TOML.
  - UTF-8-SIG tolerant reader; remove unused utilities; add type coercion.
  - Tests: BOM-encoded CSV; legacy fallback; include_dry_run toggle.

- V2: Tests
  - DRY fabricated confirm path: assert fills created and synthetic deal ref recorded.
  - logs.dir override honored: custom directory respected across trades & fills.

## Soon (Medium)
- Paths standardisation sweep
  - Ensure all writers use trades.csv + trades_fills.csv; mark trade_log.csv as [Legacy compat] readers only.
- Health dashboard input
  - Point summary.py to trades.csv first; add explicit metadata flag when falling back to legacy.

## V3 Preparation
- Refactor CLI (run_once_cmd.py ~503 lines)
  - Split into parse_args / execute_once / enrich / logs modules.
  - Keep CLI UX stable; tests unchanged.

## Notes
- Tag v2.0.0-stable created locally & pushed; future work stays private.
- Do not open public issues or PRs for this repo until explicitly approved.
