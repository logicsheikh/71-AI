"""Configuration loading and validation for the dataset pipeline."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "configs" / "dataset.json"

REQUIRED_KEYS = (
    "schema_version",
    "registry_path",
    "data_dir",
    "reports_dir",
    "default_collect_limit",
    "user_agent",
    "request_timeout_seconds",
    "max_retries",
    "min_chars",
    "max_chars",
    "min_letters",
    "min_unique_word_ratio",
    "language_thresholds",
    "validation_fraction",
    "split_seed",
    "allowed_licenses",
)


class ConfigError(ValueError):
    """Raised when a configuration file is missing or invalid."""


def load_json_file(path: Path | str) -> dict[str, Any]:
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"configuration file not found: {path}")
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path} must contain a JSON object")
    return data


def validate_config(config: dict[str, Any]) -> list[str]:
    """Return a list of human-readable configuration problems."""
    errors: list[str] = []
    for key in REQUIRED_KEYS:
        if key not in config:
            errors.append(f"missing required config key: {key}")
    if errors:
        return errors
    if config["schema_version"] != 1:
        errors.append("schema_version must be 1")
    if not isinstance(config["language_thresholds"], dict):
        errors.append("language_thresholds must be an object")
    else:
        for lang in ("bn", "en"):
            thresholds = config["language_thresholds"].get(lang)
            if not isinstance(thresholds, dict) or not thresholds:
                errors.append(f"language_thresholds.{lang} must be a non-empty object")
        bn = config["language_thresholds"].get("bn") or {}
        en = config["language_thresholds"].get("en") or {}
        for key, container in (("min_bengali_ratio", bn), ("min_latin_ratio", en)):
            value = container.get(key)
            if not isinstance(value, (int, float)) or not 0 < value <= 1:
                errors.append(f"language threshold {key} must be in (0, 1]")
    if not isinstance(config["validation_fraction"], (int, float)) or not 0 <= config["validation_fraction"] < 1:
        errors.append("validation_fraction must be in [0, 1)")
    if not isinstance(config["min_chars"], int) or config["min_chars"] < 1:
        errors.append("min_chars must be a positive integer")
    if not isinstance(config["max_chars"], int) or config["max_chars"] < config["min_chars"]:
        errors.append("max_chars must be an integer >= min_chars")
    if not isinstance(config["allowed_licenses"], list) or not config["allowed_licenses"]:
        errors.append("allowed_licenses must be a non-empty list")
    if not isinstance(config["default_collect_limit"], int) or config["default_collect_limit"] < 1:
        errors.append("default_collect_limit must be a positive integer")
    return errors


def load_config(path: Path | str | None = None) -> dict[str, Any]:
    """Load and validate the dataset configuration."""
    config = load_json_file(path or DEFAULT_CONFIG_PATH)
    errors = validate_config(config)
    if errors:
        raise ConfigError("; ".join(errors))
    config["_config_path"] = str(Path(path) if path else DEFAULT_CONFIG_PATH)
    return config


def resolve_path(config: dict[str, Any], key: str, root: Path | str | None = None) -> Path:
    """Resolve a path-valued config entry relative to the project root."""
    base = Path(root) if root is not None else PROJECT_ROOT
    value = config.get(key)
    if not value:
        raise ConfigError(f"config key has no path value: {key}")
    path = Path(value)
    return path if path.is_absolute() else base / path
