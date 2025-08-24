from __future__ import annotations
import csv
import datetime as dt
import json
from pathlib import Path
from typing import Dict, Any, List, Optional

Row = Dict[str, str]
EXPECTED_COLS = {
    "decision",
    "raw_decision",
    "final_decision",
    "score",
    "epic",
    "symbol",
    "ticker",
    "risk.ok",
    "risk_ok",
    "risk.reason",
    "risk_reason",
    "risk.which",
    "risk_which",
    "timestamp",
    "time",
    "ts",
    "datetime",
}

# ------------------ parsing helpers ------------------


def _parse_date(s: str) -> Optional[dt.datetime]:
    """
    Best-effort parse:
      - ISO 8601 with optional Z or timezone offset
      - 'YYYY-MM-DD HH:MM:SS' / 'YYYY-MM-DDTHH:MM:SS'
      - 'YYYY-MM-DD'
    Returns naive datetime in local time basis for comparisons within this module.
    """
    if not s:
        return None
    t = s.strip()
    # Normalize Z → +00:00 for fromisoformat
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    # Try ISO first
    try:
        # fromisoformat supports "YYYY-mm-dd[ T]HH:MM:SS[.ffffff][+HH:MM]"
        d = dt.datetime.fromisoformat(t)
        # Drop tzinfo for simple comparisons against naive since_dt
        return d.replace(tzinfo=None)
    except Exception:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(t, fmt)
        except Exception:
            pass
    return None


def _parse_since(since: Optional[str]) -> Optional[dt.datetime]:
    if not since:
        return None
    s = since.strip()
    if s.endswith("d") and s[:-1].isdigit():
        return dt.datetime.now() - dt.timedelta(days=int(s[:-1]))
    return _parse_date(s)


def _read_csv_rows(trade_csv: Path) -> List[Row]:
    """Robust CSV reader: trims keys/values, drops None keys, coerces None values; BOM-safe."""
    if not trade_csv.exists():
        return []
    rows: List[Row] = []
    with trade_csv.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cleaned: Dict[str, str] = {}
            for k, v in row.items():
                if k is None:
                    continue
                ks = k.strip() if isinstance(k, str) else str(k)
                if isinstance(v, str):
                    vs = v.strip()
                elif v is None:
                    vs = ""
                else:
                    vs = str(v)
                cleaned[ks] = vs
            if cleaned:
                rows.append(cleaned)
    return rows


def _flatten_log_obj(obj: Dict[str, Any]) -> Row:
    """Flatten a run_loop JSON object into a CSV-like row."""
    out: Row = {}
    # timestamp: not always present; best-effort
    for k in ("timestamp", "time", "ts", "datetime"):
        if k in obj:
            out[k] = str(obj[k])
            break
    # basic fields
    for k in ("decision", "raw_decision", "final_decision", "score", "epic", "symbol", "ticker"):
        if k in obj and obj[k] is not None:
            out[k] = str(obj[k])
    # sentiment score sometimes stored under "sentiment": {"score": ...}
    if "sentiment" in obj and isinstance(obj["sentiment"], dict) and "score" in obj["sentiment"]:
        out.setdefault("score", str(obj["sentiment"]["score"]))
    # risk flatten
    if "risk" in obj and isinstance(obj["risk"], dict):
        if "ok" in obj["risk"]:
            out["risk.ok"] = str(obj["risk"]["ok"]).lower()
        for k in ("reason", "which"):
            if k in obj["risk"] and obj["risk"][k] not in (None, ""):
                out[f"risk.{k}"] = str(obj["risk"][k])
    return out


def _read_runloop_json_logs(logs_dir: Path, max_days: int = 14) -> List[Row]:
    """Read recent run_loop_YYYY-MM-DD.log files and extract JSON lines."""
    if not logs_dir.exists():
        return []
    files = sorted(logs_dir.glob("run_loop_*.log"), key=lambda p: p.name, reverse=True)[:max_days]
    out: List[Row] = []
    for p in files:
        try:
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if not line or not (line.startswith("{") and line.endswith("}")):
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if isinstance(obj, dict):
                    flat = _flatten_log_obj(obj)
                    if flat:
                        out.append(flat)
        except Exception:
            continue
    return out


def _flt(v: Optional[str]) -> Optional[float]:
    try:
        return (
            float(v)
            if v
            not in (
                None,
                "",
            )
            else None
        )
    except Exception:
        return None


# ------------------ main API ------------------


def summarize(
    *, logs_dir: Path, since: Optional[str] = None, epic: Optional[str] = None, tail: int = 20
) -> Dict[str, Any]:
    # prefer canonical trades.csv; fall back to legacy trade_log.csv
    trades_csv = logs_dir / "trades.csv"
    trade_log = logs_dir / "trade_log.csv"
    fills_log = logs_dir / "trades_fills.csv"

    since_dt = _parse_since(since)

    # 1) Try CSV first (canonical preferred)
    path = trades_csv if trades_csv.exists() else trade_log
    csv_rows: List[Row] = _read_csv_rows(path)

    # 2) If CSV looks malformed (no expected columns), fall back to run_loop logs
    cols_in_csv = set(k for r in csv_rows for k in r.keys())
    looks_bad = (not cols_in_csv) or (cols_in_csv.isdisjoint(EXPECTED_COLS))
    if looks_bad:
        rows: List[Row] = _read_runloop_json_logs(logs_dir)
        source = "run_loop_logs"
    else:
        rows = csv_rows
        source = "trades.csv" if path == trades_csv else "trade_log.csv"

    # Time filter (best-effort)
    if since_dt and rows:
        ts_col = next((c for c in ("timestamp", "time", "ts", "datetime") if c in rows[0]), None)
        if ts_col:
            rows = [r for r in rows if (d := _parse_date(r.get(ts_col, ""))) and d >= since_dt]

    # Epic filter (best-effort)
    if epic and rows:
        epic_col = next((c for c in ("epic", "symbol", "ticker") if c in rows[0]), None)
        if epic_col:
            rows = [r for r in rows if r.get(epic_col, "").upper() == epic.upper()]

    totals = {"total": 0, "buy": 0, "sell": 0, "hold": 0, "no_trade": 0, "blocked": 0}
    scores: List[float] = []
    blocked_by_reason: Dict[str, int] = {}
    risk_by_which: Dict[str, int] = {}

    cols = set(k for r in rows for k in r.keys())

    # Action vs. outcome:
    action_col = next(
        (c for c in ("decision", "raw_decision", "final_decision") if c in cols), None
    )
    final_col = "final_decision" if "final_decision" in cols else None

    score_col = "score" if "score" in cols else None
    risk_ok_col = "risk.ok" if "risk.ok" in cols else ("risk_ok" if "risk_ok" in cols else None)
    risk_reason_col = next((c for c in ("risk.reason", "risk_reason") if c in cols), None)
    risk_which_col = next((c for c in ("risk.which", "risk_which") if c in cols), None)

    for r in rows:
        totals["total"] += 1

        # ACTION COUNTS
        action = (r.get(action_col, "") if action_col else "").upper()
        if action in ("BUY", "SELL", "HOLD"):
            totals[action.lower()] += 1

        # OUTCOME COUNTS (NO_TRADE)
        outcome = (r.get(final_col, "") if final_col else "").upper()
        if outcome == "NO_TRADE" or action in ("", "NO_TRADE"):
            totals["no_trade"] += 1

        # SCORES
        sc = _flt(r.get(score_col)) if score_col else None
        if sc is not None:
            scores.append(sc)

        # BLOCKED detection
        blocked = False
        if risk_ok_col and r.get(risk_ok_col, "").lower() in ("false", "0", "no"):
            blocked = True
        if (not blocked) and (outcome == "NO_TRADE"):
            # treat presence of reason/which as block signals
            if (risk_reason_col and r.get(risk_reason_col)) or (
                risk_which_col and r.get(risk_which_col)
            ):
                blocked = True

        if blocked:
            totals["blocked"] += 1
            reason = (r.get(risk_reason_col, "") if risk_reason_col else "") or "unknown"
            which = (r.get(risk_which_col, "") if risk_which_col else "") or "unknown"
            blocked_by_reason[reason] = blocked_by_reason.get(reason, 0) + 1
            risk_by_which[which] = risk_by_which.get(which, 0) + 1

    recent = rows[-tail:] if tail and rows else []
    # Also provide a blocked-only tail
    blocked_tail: List[Row] = []
    if recent:
        for r in reversed(recent):
            ok_val = (r.get("risk.ok") or r.get("risk_ok") or "").lower()
            final = (r.get("final_decision") or "").upper()
            if (ok_val in ("false", "0", "no")) or (
                final == "NO_TRADE"
                and (
                    r.get("risk.reason")
                    or r.get("risk_reason")
                    or r.get("risk.which")
                    or r.get("risk_which")
                )
            ):
                blocked_tail.append(r)
            if len(blocked_tail) >= tail:
                break
        blocked_tail = list(reversed(blocked_tail))

    return {
        "inputs": {"logs_dir": str(logs_dir), "since": since, "epic": epic, "tail": tail},
        "counts": totals,
        "risk_blocked_total": totals["blocked"],
        "score": {
            "n": len(scores),
            "mean": (sum(scores) / len(scores)) if scores else None,
            "median": (sorted(scores)[len(scores) // 2] if scores else None),
            "min": (min(scores) if scores else None),
            "max": (max(scores) if scores else None),
        },
        "blocked_by_reason": blocked_by_reason,
        "risk_by_which": risk_by_which,
        "files": {
            "trades.csv": trades_csv.exists(),
            "trade_log.csv": trade_log.exists(),
            "trades_fills.csv": fills_log.exists(),
        },
        "recent_tail": recent,
        "recent_tail_blocked": blocked_tail,
        "hygiene": {
            "trade_log_exists": trade_log.exists(),
            "rows": len(rows),
            "columns": sorted(list(cols)) if cols else [],
            "source": source,
        },
    }


def to_text(summary: Dict[str, Any]) -> str:
    c = summary["counts"]
    s = summary["score"]
    lines = []
    lines.append("HEALTH DASHBOARD")
    lines.append(
        f"logs_dir: {summary['inputs']['logs_dir']}  since: {summary['inputs']['since']}  epic: {summary['inputs']['epic']}"
    )
    lines.append("")
    lines.append("Counts:")
    lines.append(
        f"  total={c['total']}  buy={c['buy']}  sell={c['sell']}  hold={c['hold']}  no_trade={c['no_trade']}  blocked={c['blocked']}"
    )
    lines.append("Scores:")
    lines.append(
        f"  n={s['n']}  mean={s['mean']!r}  median={s['median']!r}  min={s['min']!r}  max={s['max']!r}"
    )
    if summary["blocked_by_reason"] or summary.get("risk_by_which"):
        lines.append("Risk blocks:")
        if summary.get("risk_by_which"):
            lines.append("  by which:")
            for k, v in sorted(summary["risk_by_which"].items(), key=lambda kv: (-kv[1], kv[0])):
                lines.append(f"    {k}: {v}")
        if summary["blocked_by_reason"]:
            lines.append("  by reason:")
            for k, v in sorted(
                summary["blocked_by_reason"].items(), key=lambda kv: (-kv[1], kv[0])
            ):
                lines.append(f"    {k}: {v}")
    lines.append("")
    lines.append("Hygiene:")
    lines.append(
        f"  trades.csv={summary['files']['trades.csv']}  trade_log.csv={summary['files']['trade_log.csv']}  trades_fills.csv={summary['files']['trades_fills.csv']}"
    )
    src = summary["hygiene"].get("source", "")
    cols = ", ".join(summary["hygiene"].get("columns", []))
    lines.append(f"  rows={summary['hygiene']['rows']}  columns={cols or '(none)'}  source={src}")
    lines.append("")
    lines.append("Recent tail (all):")
    for r in summary.get("recent_tail", []):
        ts = r.get("timestamp") or r.get("time") or r.get("ts") or ""
        ep = r.get("epic") or r.get("symbol") or r.get("ticker") or ""
        action = r.get("decision") or r.get("raw_decision") or r.get("final_decision") or ""
        sc = r.get("score") or ""
        lines.append(f"  {ts} {ep} {action} {sc}".rstrip())
    if summary.get("recent_tail_blocked"):
        lines.append("")
        lines.append("Recent tail (blocked):")
        for r in summary.get("recent_tail_blocked", []):
            ts = r.get("timestamp") or r.get("time") or r.get("ts") or ""
            ep = r.get("epic") or r.get("symbol") or r.get("ticker") or ""
            action = r.get("decision") or r.get("raw_decision") or r.get("final_decision") or ""
            reason = (
                r.get("risk.reason")
                or r.get("risk_reason")
                or r.get("risk.which")
                or r.get("risk_which")
                or ""
            )
            lines.append(f"  {ts} {ep} {action} [{reason}]")
    return "\n".join(lines)


def to_html(summary: Dict[str, Any]) -> str:
    def esc(x: Any) -> str:
        return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    c = summary["counts"]
    s = summary["score"]
    rec = summary.get("recent_tail", [])
    rec_blocked = summary.get("recent_tail_blocked", [])
    cols: List[str] = summary["hygiene"].get("columns", [])
    rows_html = []
    for r in rec:
        tds = (
            "".join(f"<td>{esc(r.get(col,''))}</td>" for col in cols)
            if cols
            else "".join(f"<td>{esc(v)}</td>" for v in r.values())
        )
        rows_html.append(f"<tr>{tds}</tr>")
    blocked_rows = "".join(
        f"<tr><td>{esc(k)}</td><td>{v}</td></tr>"
        for k, v in sorted(summary["blocked_by_reason"].items(), key=lambda kv: (-kv[1], kv[0]))
    )
    which_rows = "".join(
        f"<tr><td>{esc(k)}</td><td>{v}</td></tr>"
        for k, v in sorted(summary.get("risk_by_which", {}).items(), key=lambda kv: (-kv[1], kv[0]))
    )
    blocked_tail_html = "".join(
        f"<tr><td>{esc(r.get('timestamp') or r.get('time') or r.get('ts') or '')}</td>"
        f"<td>{esc(r.get('epic') or r.get('symbol') or r.get('ticker') or '')}</td>"
        f"<td>{esc(r.get('decision') or r.get('raw_decision') or r.get('final_decision') or '')}</td>"
        f"<td>{esc(r.get('risk.reason') or r.get('risk_reason') or r.get('risk.which') or r.get('risk_which') or '')}</td></tr>"
        for r in rec_blocked
    )
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Health Dashboard</title>
<style>
body{{font-family:system-ui,Segoe UI,Arial,sans-serif;margin:20px}}
h1{{margin:0 0 8px 0}} table{{border-collapse:collapse;margin-top:10px}}
td,th{{border:1px solid #ddd;padding:6px 8px;font-size:14px}}
th{{background:#f5f5f5;text-align:left}}
.small{{color:#666;font-size:12px}}
.kpi{{display:flex;gap:12px;flex-wrap:wrap;margin:10px 0}}
.kpi div{{background:#fafafa;border:1px solid #eee;padding:8px 10px;border-radius:6px}}
.section{{margin-top:18px}}
</style></head><body>
<h1>Health Dashboard</h1>
<div class="small">logs_dir={esc(summary['inputs']['logs_dir'])} since={esc(summary['inputs']['since'])} epic={esc(summary['inputs']['epic'])}</div>
<div class="kpi">
  <div>total <b>{c['total']}</b></div>
  <div>buy <b>{c['buy']}</b></div>
  <div>sell <b>{c['sell']}</b></div>
  <div>hold <b>{c['hold']}</b></div>
  <div>no_trade <b>{c['no_trade']}</b></div>
  <div>blocked <b>{c['blocked']}</b></div>
</div>
<div class="kpi">
  <div>scores n <b>{s['n']}</b></div>
  <div>mean <b>{s['mean']}</b></div>
  <div>median <b>{s['median']}</b></div>
  <div>min <b>{s['min']}</b></div>
  <div>max <b>{s['max']}</b></div>
</div>
<div class="section">
  <h3>Risk blocks by which</h3>
  <table><tr><th>which</th><th>count</th></tr>{which_rows or "<tr><td colspan='2'>None</td></tr>"}</table>
</div>
<div class="section">
  <h3>Blocked by reason</h3>
  <table><tr><th>reason</th><th>count</th></tr>{blocked_rows or "<tr><td colspan='2'>None</td></tr>"}</table>
</div>
<div class="section">
  <h3>Recent tail (all)</h3>
  <table><tr>{"".join(f"<th>{esc(c)}</th>" for c in cols) if cols else "<th>row</th>"}</tr>
{''.join(rows_html) or "<tr><td>No rows</td></tr>"}
  </table>
</div>
<div class="section">
  <h3>Recent tail (blocked only)</h3>
  <table><tr><th>timestamp</th><th>epic</th><th>action</th><th>reason/which</th></tr>
{blocked_tail_html or "<tr><td colspan='4'>None</td></tr>"}
  </table>
</div>
</body></html>"""
