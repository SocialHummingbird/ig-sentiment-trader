import importlib


def test_imports():
    importlib.import_module("src.app.cli.__main__")
    importlib.import_module("src.app.cli.ig_cmd")
    importlib.import_module("src.app.util.toml_loader")
