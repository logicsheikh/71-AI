#!/usr/bin/env python3
"""Validate the dataset source registry against schema and policy rules."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import _bootstrap  # noqa: F401

from dataset.config import load_config, resolve_path
from dataset.sources.registry import load_registry_document
from dataset.validators.registry_validator import validate_registry_document


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=None, help="path to dataset config JSON")
    parser.add_argument("--registry", default=None, help="override registry path")
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        registry_path = (
            Path(args.registry)
            if args.registry
            else resolve_path(config, "registry_path")
        )
        document = load_registry_document(registry_path)
    except Exception as exc:  # configuration / IO errors are user-facing failures
        print(f"error: {exc}", file=sys.stderr)
        return 1
    errors = validate_registry_document(document, config)
    if errors:
        print(f"registry validation failed with {len(errors)} error(s):", file=sys.stderr)
        for error in errors:
            print(f" - {error}", file=sys.stderr)
        return 1
    print(f"registry OK: {len(document['sources'])} source(s) validated in {registry_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
