"""Semantic validation of the dataset source registry."""

from __future__ import annotations

import re
from typing import Any

from ..collectors import collector_names

SOURCE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
REQUIRED_FIELDS = (
    "id",
    "name",
    "url",
    "collector",
    "language",
    "license",
    "license_url",
    "attribution",
    "enabled",
    "params",
)
DEFAULT_ALLOWED_LICENSES = (
    "CC-BY-SA-4.0",
    "CC-BY-4.0",
    "CC0-1.0",
    "ODC-BY-1.0",
    "MIT",
    "Apache-2.0",
)
SUPPORTED_LANGUAGES = ("bn", "en")


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_registry_document(
    document: Any, config: dict[str, Any] | None = None
) -> list[str]:
    """Return a list of validation errors for a registry document (empty = valid)."""
    errors: list[str] = []
    if not isinstance(document, dict):
        return ["registry must be a JSON object"]
    if document.get("schema_version") != 1:
        errors.append("schema_version must be 1")
    sources = document.get("sources")
    if not isinstance(sources, list) or not sources:
        errors.append("sources must be a non-empty list")
        return errors

    allowed_licenses = set(
        (config or {}).get("allowed_licenses") or DEFAULT_ALLOWED_LICENSES
    )
    known_collectors = set(collector_names())
    seen_ids: set[str] = set()
    enabled_count = 0

    for index, source in enumerate(sources):
        prefix = f"sources[{index}]"
        if not isinstance(source, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        source_id = source.get("id")
        label = f"{prefix} ({source_id})" if isinstance(source_id, str) else prefix

        for field in REQUIRED_FIELDS:
            if field not in source:
                errors.append(f"{label}: missing required field '{field}'")

        if not _non_empty_str(source_id):
            errors.append(f"{label}: id must be a non-empty string")
        elif not SOURCE_ID_RE.match(source_id):
            errors.append(f"{label}: id must match {SOURCE_ID_RE.pattern}")
        elif source_id in seen_ids:
            errors.append(f"{label}: duplicate source id")
        else:
            seen_ids.add(source_id)

        for field in ("name", "license_url", "attribution"):
            if field in source and not _non_empty_str(source[field]):
                errors.append(f"{label}: {field} must be a non-empty string")

        url = source.get("url")
        if not _non_empty_str(url) or not str(url).startswith("https://"):
            errors.append(f"{label}: url must be an https:// URL")

        license_url = source.get("license_url")
        if _non_empty_str(license_url) and not str(license_url).startswith("https://"):
            errors.append(f"{label}: license_url must be an https:// URL")

        collector = source.get("collector")
        if not isinstance(collector, str) or collector not in known_collectors:
            errors.append(
                f"{label}: collector must be one of {sorted(known_collectors)}"
            )
        language = source.get("language")
        if language not in SUPPORTED_LANGUAGES:
            errors.append(f"{label}: language must be one of {list(SUPPORTED_LANGUAGES)}")
        license_name = source.get("license")
        if not isinstance(license_name, str) or license_name not in allowed_licenses:
            errors.append(f"{label}: license {license_name!r} is not in allowed_licenses")
        enabled = source.get("enabled")
        if not isinstance(enabled, bool):
            errors.append(f"{label}: enabled must be a boolean")
        elif enabled:
            enabled_count += 1
        params = source.get("params")
        if not isinstance(params, dict):
            errors.append(f"{label}: params must be an object")
        else:
            if isinstance(collector, str) and collector in known_collectors:
                from ..collectors import get_collector

                for required in get_collector(collector).required_params:
                    value = params.get(required)
                    if not _non_empty_str(value):
                        errors.append(f"{label}: params.{required} is required")
            if "limit" in params and (
                not isinstance(params["limit"], int) or params["limit"] < 1
            ):
                errors.append(f"{label}: params.limit must be a positive integer")
            if "offset" in params and (
                not isinstance(params["offset"], int) or params["offset"] < 0
            ):
                errors.append(f"{label}: params.offset must be a non-negative integer")

    if enabled_count == 0:
        errors.append("at least one source must be enabled")
    return errors
