#!/usr/bin/env python3
"""Validate the processed dataset and write validation_report.json."""

from __future__ import annotations

import argparse
import sys

import _bootstrap  # noqa: F401

from dataset.config import load_config
from dataset.pipeline import validate_dataset


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=None, help="path to dataset config JSON")
    parser.add_argument("--date", default=None, help="UTC date label YYYY-MM-DD (default: today)")
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        report = validate_dataset(config, date=args.date)
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for check in report["checks"]:
        print(f"{check['status'].upper():4} {check['id']}: {check['description']}")
    print(
        f"validation {'PASSED' if report['passed'] else 'FAILED'}: "
        f"documents={report['totals']['documents']} errors={len(report['errors'])} "
        f"warnings={len(report['warnings'])}"
    )
    if not report["passed"]:
        for error in report["errors"]:
            print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
