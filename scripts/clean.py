#!/usr/bin/env python3
"""Clean, normalize, deduplicate, and split collected raw records."""

from __future__ import annotations

import argparse
import sys

import _bootstrap  # noqa: F401

from dataset.config import load_config
from dataset.pipeline import clean_dataset


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=None, help="path to dataset config JSON")
    parser.add_argument("--date", default=None, help="UTC date label YYYY-MM-DD (default: today)")
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        manifest = clean_dataset(config, date=args.date)
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(
        f"cleaned {manifest['input_records']} raw record(s) -> {manifest['kept_records']} document(s); "
        f"splits={manifest['splits']} languages={manifest['languages']}"
    )
    if manifest["drop_reasons"]:
        print(f"drop_reasons={manifest['drop_reasons']}")
    return 0 if manifest["kept_records"] > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
