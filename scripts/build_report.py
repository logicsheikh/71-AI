#!/usr/bin/env python3
"""Generate reports/dataset_stats.{json,md} from the validated dataset."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import _bootstrap  # noqa: F401

from dataset.config import load_config, resolve_path
from dataset.pipeline import build_report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=None, help="path to dataset config JSON")
    parser.add_argument("--date", default=None, help="UTC date label YYYY-MM-DD (default: today)")
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        report = build_report(config, date=args.date)
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1
    reports_dir = resolve_path(config, "reports_dir")
    print(f"wrote {Path(reports_dir) / 'dataset_stats.md'}")
    print(f"wrote {Path(reports_dir) / 'dataset_stats.json'}")
    print(
        f"documents={report['totals']['documents']} characters={report['totals']['characters']} "
        f"validation={'PASSED' if report['validation']['passed'] else 'FAILED'}"
    )
    return 0 if report["validation"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
