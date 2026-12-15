"""Command-line interface for folio-md."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .core import build_archive


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="folio-md",
        description="Turn a folder of Markdown notes into a searchable static HTML archive.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    build = subparsers.add_parser("build", help="build or refresh an archive")
    build.add_argument("source", type=Path, help="folder containing .md or .markdown notes")
    build.add_argument("--output", "-o", type=Path, default=Path("site"), help="output folder (default: ./site)")
    build.add_argument("--title", default="My Notes", help="archive title shown on generated pages")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = make_parser()
    args = parser.parse_args(argv)
    if args.command == "build":
        try:
            count = build_archive(args.source, args.output, args.title)
        except (OSError, UnicodeError, ValueError) as error:
            print(f"folio-md: error: {error}", file=sys.stderr)
            return 2
        print(f"Built {count} note{'s' if count != 1 else ''} in {args.output.expanduser().resolve()}")
        return 0
    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
