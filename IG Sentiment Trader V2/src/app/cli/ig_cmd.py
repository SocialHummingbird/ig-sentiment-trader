import json
import sys

from ..config.credentials import load_ig_credentials, CredentialError


def add_ig_subparser(subs):
    """Wire IG-related subcommands into the main parser."""
    p = subs.add_parser("ig-login", help="Validate ig.toml credentials (prints result)")
    p.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    p.set_defaults(func=main_ig_login)

    h = subs.add_parser("ig-health", help="Health check: validate ig.toml, exit code only")
    h.set_defaults(func=main_ig_health)


def main_ig_login(args):
    try:
        creds = load_ig_credentials()
        if getattr(args, "json", False):
            print(
                json.dumps(
                    {
                        "stage": "ok",
                        "env": creds.get("env", "unknown"),
                        "has_identifier": bool(creds.get("identifier")),
                        "has_password": bool(creds.get("password")),
                        "has_api_key": bool(creds.get("api_key")),
                    }
                )
            )
        else:
            print(f"IG credentials ok (env={creds.get('env', 'unknown')})")
        return 0
    except CredentialError as e:
        if getattr(args, "json", False):
            print(json.dumps({"stage": "error", "reason": str(e)}))
        else:
            print(f"IG credential error: {e}", file=sys.stderr)
        return 1


def main_ig_health(_args):
    try:
        load_ig_credentials()
        return 0
    except CredentialError:
        return 1
