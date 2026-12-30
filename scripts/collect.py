#!/usr/bin/env python3
"""Collect raw dataset records from approved registry sources."""

from __future__ import annotations

import argparse
import sys

import _bootstrap  # noqa: F401

from dataset.config import load_config
from dataset.pipeline import PipelineError, collect_dataset


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=None, help="path to dataset config JSON")
    parser.add_argument("--date", default=None, help="UTC date label YYYY-MM-DD (default: today)")
    parser.add_argument(
        "--sources",
        default="",
        help="comma-separated source ids (default: all enabled sources)",
    )
    parser.add_argument("--limit", type=int, default=None, help="override per-source record limit")
    args = parser.parse_args(argv)
    source_ids = [item.strip() for item in args.sources.split(",") if item.strip()]
    try:
        config = load_config(args.config)
        manifest = collect_dataset(
            config,
            date=args.date,
            source_ids=source_ids or None,
            limit=args.limit,
        )
    except Exception as exc:  # noqa: BLE001 - CLI reports any failure clearly
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for entry in manifest["sources"]:
        print(
            f"{entry['id']}: status={entry['status']} records={entry['records']} "
            f"requests={entry['requests']}"
        )
        for error in entry["errors"]:
            print(f"  error: {error}", file=sys.stderr)
    print(
        f"collected {manifest['total_records']} raw record(s) for {manifest['date']}; "
        f"failed_sources={manifest['failed_sources']}"
    )
    if manifest["failed_sources"]:
        print("error: one or more sources failed to collect", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
