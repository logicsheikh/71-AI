#!/usr/bin/env python3
"""Package a validated dataset into a checksummed release archive."""

from __future__ import annotations

import argparse
import json
import sys

import _bootstrap  # noqa: F401

from dataset.config import load_config
from dataset.pipeline import package_dataset


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=None, help="path to dataset config JSON")
    parser.add_argument("--date", default=None, help="UTC date label YYYY-MM-DD (default: today)")
    parser.add_argument("--version", default=None, help="release version (default: 71-ai-dataset-<date>)")
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        result = package_dataset(config, date=args.date, version=args.version)
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
