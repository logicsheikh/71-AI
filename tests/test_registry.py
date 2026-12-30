from __future__ import annotations

import copy

import pytest

from dataset.sources.registry import RegistryError, load_registry_document, load_registry
from dataset.validators.registry_validator import validate_registry_document


def test_real_registry_is_valid(base_config, registry):
    assert registry.schema_version == 1
    assert len(registry.sources) == 4
    assert {source.language for source in registry.sources} == {"bn", "en"}
    document = load_registry_document("dataset/sources/registry.json")
    assert validate_registry_document(document, base_config) == []


def test_registry_selection_helpers(registry):
    enabled = registry.enabled()
    assert len(enabled) == 4
    selected = registry.select(["hf-wikipedia-bn", "hf-fineweb-en"])
    assert [source.id for source in selected] == ["hf-wikipedia-bn", "hf-fineweb-en"]
    assert [source.id for source in registry.select(None)] == [s.id for s in enabled]
    with pytest.raises(RegistryError):
        registry.by_id("missing")
    with pytest.raises(RegistryError):
        registry.select(["missing"])


def test_disabled_source_cannot_be_selected(base_config):
    document = load_registry_document("dataset/sources/registry.json")
    document["sources"][0]["enabled"] = False
    path = base_config["_config_path"]
    assert path
    # Build an in-memory Registry through the public loader using a temp file.
    import json
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp:
        registry_path = Path(tmp) / "registry.json"
        registry_path.write_text(json.dumps(document), encoding="utf-8")
        registry = load_registry(registry_path)
        assert len(registry.enabled()) == 3
        with pytest.raises(RegistryError, match="disabled"):
            registry.select([document["sources"][0]["id"]])


def _valid_document() -> dict:
    return load_registry_document("dataset/sources/registry.json")


def test_validator_reports_duplicate_ids(base_config):
    document = _valid_document()
    duplicate = copy.deepcopy(document["sources"][0])
    document["sources"].append(duplicate)
    errors = validate_registry_document(document, base_config)
    assert any("duplicate source id" in error for error in errors)


@pytest.mark.parametrize(
    ("field", "value", "expected"),
    [
        ("language", "fr", "language must be one of"),
        ("license", "PROPRIETARY", "not in allowed_licenses"),
        ("collector", "unknown", "collector must be one of"),
        ("url", "http://insecure.test", "https://"),
        ("enabled", "yes", "enabled must be a boolean"),
        ("attribution", "", "attribution must be a non-empty string"),
    ],
)
def test_validator_rejects_invalid_fields(base_config, field, value, expected):
    document = _valid_document()
    document["sources"][0][field] = value
    errors = validate_registry_document(document, base_config)
    assert any(expected in error for error in errors), errors


def test_validator_checks_collector_required_params_and_limits(base_config):
    document = _valid_document()
    del document["sources"][0]["params"]["dataset"]
    document["sources"][0]["params"]["limit"] = 0
    errors = validate_registry_document(document, base_config)
    assert any("params.dataset is required" in error for error in errors)
    assert any("params.limit must be a positive integer" in error for error in errors)


def test_validator_requires_at_least_one_enabled_source(base_config):
    document = _valid_document()
    for source in document["sources"]:
        source["enabled"] = False
    errors = validate_registry_document(document, base_config)
    assert any("at least one source must be enabled" in error for error in errors)


def test_validator_rejects_empty_registry(base_config):
    errors = validate_registry_document({"schema_version": 1, "sources": []}, base_config)
    assert "sources must be a non-empty list" in errors
