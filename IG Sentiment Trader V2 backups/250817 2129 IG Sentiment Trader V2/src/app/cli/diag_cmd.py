import argparse
import json

from .ig_cmd import main_ig_login
from .openai_cmd import main_openai_login


def build_parser(subs):
    p = subs.add_parser("diag", help="No-network diagnostics: credential presence & key checks")
    p.set_defaults(func=main)


# Shim for __main__.py compatibility
def add_diag_subparser(subs):
    build_parser(subs)


def _capture_json(func):
    """Run a login command in JSON mode, capture its stdout."""
    import io
    import contextlib

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = func(argparse.Namespace(json=True))
    try:
        data = json.loads(buf.getvalue())
    except json.JSONDecodeError:
        data = {"stage": "error", "reason": "invalid JSON"}
    return rc, data


def main(_args):
    rc_ig, ig_data = _capture_json(main_ig_login)
    rc_oa, oa_data = _capture_json(main_openai_login)

    out = {
        "stage": "ok" if rc_ig == 0 and rc_oa == 0 else "error",
        "diag": {"ig": ig_data, "openai": oa_data},
    }
    print(json.dumps(out))
    return 0 if out["stage"] == "ok" else 1
