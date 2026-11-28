"""Command-line interface for SafeSeed."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from safeseed.core import scrub_csv_text, scrub_json_text, scrub_text


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="safeseed",
        description="SafeSeed — Deterministic local PII scrubber for CSV, JSON, and text/SQL.",
    )
    parser.add_argument("input", type=Path, help="Path to input file (.csv, .json, .sql, .txt)")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Path to write scrubbed output")
    parser.add_argument(
        "--salt",
        default="safeseed-default",
        help="Salt for deterministic anonymization (preserves referential integrity across files)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.input.exists():
        print(f"Error: Input file not found: {args.input}", file=sys.stderr)
        return 1

    raw = args.input.read_text(encoding="utf-8")
    suffix = args.input.suffix.lower()

    if suffix == ".csv":
        scrubbed = scrub_csv_text(raw, salt=args.salt)
    elif suffix == ".json":
        scrubbed = scrub_json_text(raw, salt=args.salt)
    else:
        scrubbed = scrub_text(raw, salt=args.salt)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(scrubbed, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
