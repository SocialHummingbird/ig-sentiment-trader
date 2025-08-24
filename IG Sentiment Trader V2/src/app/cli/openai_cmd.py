import json
import sys

from ..config.credentials import load_openai_credentials, CredentialError


def add_openai_subparser(subs):
    """Wire OpenAI-related subcommands into the main parser."""
    p = subs.add_parser("openai-login", help="Validate openai.toml (prints result)")
    p.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    p.set_defaults(func=main_openai_login)

    h = subs.add_parser("openai-health", help="Health check: validate openai.toml, exit code only")
    h.set_defaults(func=main_openai_health)


def main_openai_login(args):
    try:
        creds = load_openai_credentials()
        if getattr(args, "json", False):
            print(
                json.dumps(
                    {
                        "stage": "ok",
                        "env": creds.get("env", "unknown"),
                        "has_api_key": bool(creds.get("api_key")),
                    }
                )
            )
        else:
            print(f"OpenAI credentials ok (env={creds.get('env', 'unknown')})")
        return 0
    except CredentialError as e:
        if getattr(args, "json", False):
            print(json.dumps({"stage": "error", "reason": str(e)}))
        else:
            print(f"OpenAI credential error: {e}", file=sys.stderr)
        return 1


def main_openai_health(_args):
    try:
        load_openai_credentials()
        return 0
    except CredentialError:
        return 1
