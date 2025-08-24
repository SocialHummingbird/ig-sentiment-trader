from __future__ import annotations
import argparse
import sys
from pathlib import Path

EXCLUDE_DIRS = {
    ".git",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".idea",
    ".vscode",
    "build",
    "dist",
    ".eggs",
    "*.egg-info",
    ".DS_Store",
}
EXCLUDE_FILE_EXT = {".pyc", ".pyo", ".log"}
EXCLUDE_FILE_GLOBS = {"run_loop_*.log"}


def _is_excluded_dir(p: Path) -> bool:
    name = p.name
    if name in EXCLUDE_DIRS:
        return True
    for pat in EXCLUDE_DIRS:
        if "*" in pat and p.match(pat):
            return True
    return False


def _is_excluded_file(p: Path) -> bool:
    if p.suffix in EXCLUDE_FILE_EXT:
        return True
    for pat in EXCLUDE_FILE_GLOBS:
        if p.match(pat):
            return True
    return False


def _list_dir(p: Path):
    try:
        return sorted(p.iterdir(), key=lambda q: (q.is_file(), q.name.lower()))
    except PermissionError:
        return []


def dump_tree(root: Path, *, max_depth: int, show_files: bool, ascii_art: bool, fh) -> None:
    if ascii_art:
        elbow, tee, pipe, space = "+- ", "+- ", "|  ", "   "
    else:
        elbow, tee, pipe, space = "└─ ", "├─ ", "│  ", "   "

    def write(line: str = ""):
        fh.write(line + "\n")

    write(root.resolve().name)

    def rec(dirp: Path, prefix: str, depth: int):
        if depth == 0:
            return
        dirs = [e for e in _list_dir(dirp) if e.is_dir() and not _is_excluded_dir(e)]
        files = [e for e in _list_dir(dirp) if e.is_file() and not _is_excluded_file(e)]
        items = dirs + (files if show_files else [])
        for i, e in enumerate(items):
            last = i == len(items) - 1
            branch = elbow if last else tee
            write(prefix + branch + e.name)
            if e.is_dir():
                rec(e, prefix + (space if last else pipe), depth - 1)

    rec(root, "", max_depth)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Dump filtered repo structure.")
    ap.add_argument("--root", default=".", help="Root directory")
    ap.add_argument("--max-depth", type=int, default=6, help="Max recursion depth")
    ap.add_argument("--files", action="store_true", help="Include files")
    ap.add_argument(
        "--ascii", action="store_true", help="Use ASCII branches (+-,|) to avoid encoding issues"
    )
    ap.add_argument("--out", help="Write to this file as UTF-8 (avoids console encoding)")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.exists() or not root.is_dir():
        print(f"Invalid root: {root}", file=sys.stderr)
        return 2

    if args.out:
        outp = Path(args.out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        with outp.open("w", encoding="utf-8", newline="\n") as fh:
            dump_tree(
                root, max_depth=args.max_depth, show_files=args.files, ascii_art=args.ascii, fh=fh
            )
    else:
        # stdout path: prefer ASCII by default on Windows consoles
        ascii_default = args.ascii or (
            sys.platform.startswith("win") and (sys.stdout.encoding or "").lower() != "utf-8"
        )
        # ensure we can print without encoding errors
        dump_tree(
            root,
            max_depth=args.max_depth,
            show_files=args.files,
            ascii_art=ascii_default,
            fh=sys.stdout,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
