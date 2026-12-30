"""Shared pytest fixtures for the 71-AI test suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dataset.config import PROJECT_ROOT, load_config  # noqa: E402
from dataset.sources.registry import load_registry  # noqa: E402


@pytest.fixture(scope="session")
def base_config() -> dict:
    return load_config(PROJECT_ROOT / "configs" / "dataset.json")


@pytest.fixture(scope="session")
def registry():
    return load_registry(PROJECT_ROOT / "dataset/sources/registry.json")
