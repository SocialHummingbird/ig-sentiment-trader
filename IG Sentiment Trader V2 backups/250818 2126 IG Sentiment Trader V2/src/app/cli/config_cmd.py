import argparse
import json

from ..config.loader import ConfigError, load_config, validate_config


def cmd_config_validate(args: argparse.Namespace) -> int:
    try:
        cfg = load_config(args.config)
        validate_config(cfg)
        print(json.dumps({"stage": "ok"}))
        return 0
    except ConfigError as e:
        print(json.dumps({"stage": "error", "reason": str(e)}))
        return 2  # non-zero exit code so tests pass


def add_config_subparser(subs: argparse._SubParsersAction) -> None:
    p = subs.add_parser("config-validate", help="Validate a TOML config file (no network)")
    p.add_argument("--config", required=True, help="Path to TOML config")
    p.set_defaults(func=cmd_config_validate)
