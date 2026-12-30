from __future__ import annotations

import copy
import json
import re

import pytest

from dataset.config import (
    ConfigError,
    load_config,
    load_json_file,
    resolve_path,
    validate_config,
)
from dataset.io_utils import (
    iter_jsonl,
    read_json,
    read_jsonl,
    sha256_file,
    sha256_text,
    utc_now,
    utc_today,
    write_json,
    write_jsonl,
)


def test_default_config_is_valid_and_has_required_limits(base_config):
    assert validate_config(base_config) == []
    assert base_config["schema_version"] == 1
    assert base_config["allowed_licenses"]
    assert base_config["min_chars"] < base_config["max_chars"]
    assert 0 <= base_config["validation_fraction"] < 1
    assert base_config["language_thresholds"]["bn"]["min_bengali_ratio"] > 0
    assert base_config["language_thresholds"]["en"]["min_latin_ratio"] > 0


def test_config_files_exist_and_are_valid_json():
    for path in (
        "configs/dataset.json",
        "configs/tokenizer.json",
        "configs/model-70m.json",
        "dataset/sources/registry.json",
        "dataset/schemas/registry.schema.json",
        "dataset/schemas/raw-record.schema.json",
        "dataset/schemas/document.schema.json",
    ):
        data = read_json(path)
        assert isinstance(data, dict), path


def test_model_70m_config_is_close_to_target():
    model = read_json("configs/model-70m.json")
    vocab = model["vocab_size"]
    hidden = model["hidden_size"]
    intermediate = model["intermediate_size"]
    layers = model["num_hidden_layers"]
    params = vocab * hidden  # tied input/output embedding
    per_layer = 4 * hidden * hidden + 3 * hidden * intermediate + 2 * hidden
    params += layers * per_layer
    assert model["initialization"] == "random_from_scratch"
    assert 65_000_000 <= params <= 75_000_000
    assert params == model["estimated_parameters"]


def test_tokenizer_config_has_bn_en_special_tokens():
    tokenizer = read_json("configs/tokenizer.json")
    assert tokenizer["tokenizer_type"] == "bpe"
    assert tokenizer["vocab_size"] > 0
    assert {"<unk>", "<bos>", "<eos>", "<pad>"} <= set(tokenizer["special_tokens"])
    assert tokenizer["normalization"] == "NFC"


@pytest.mark.parametrize(
    ("mutation", "expected"),
    [
        (lambda c: c.pop("min_chars"), "missing required config key: min_chars"),
        (lambda c: c.__setitem__("schema_version", 2), "schema_version must be 1"),
        (lambda c: c.__setitem__("validation_fraction", 1.0), "validation_fraction"),
        (lambda c: c.__setitem__("min_chars", 0), "min_chars"),
        (lambda c: c.__setitem__("max_chars", 10), "max_chars"),
        (lambda c: c.__setitem__("allowed_licenses", []), "allowed_licenses"),
        (lambda c: c.__setitem__("default_collect_limit", 0), "default_collect_limit"),
        (
            lambda c: c["language_thresholds"]["bn"].__setitem__("min_bengali_ratio", 0),
            "min_bengali_ratio",
        ),
        (lambda c: c["language_thresholds"].pop("en"), "language_thresholds.en"),
    ],
)
def test_validate_config_rejects_bad_values(base_config, mutation, expected):
    config = copy.deepcopy(base_config)
    mutation(config)
    errors = validate_config(config)
    assert any(expected in error for error in errors), errors


def test_load_json_file_errors(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_json_file(tmp_path / "missing.json")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConfigError, match="invalid JSON"):
        load_json_file(bad)
    array = tmp_path / "array.json"
    array.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(ConfigError, match="JSON object"):
        load_json_file(array)


def test_load_config_invalid_raises_config_error(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"schema_version": 9}), encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(path)


def test_resolve_path_relative_and_absolute(tmp_path, base_config):
    relative = resolve_path(base_config, "data_dir", tmp_path)
    assert relative == tmp_path / "data"
    absolute_dir = tmp_path / "custom"
    config = {"data_dir": str(absolute_dir)}
    assert resolve_path(config, "data_dir", tmp_path) == absolute_dir
    with pytest.raises(ConfigError):
        resolve_path({}, "data_dir", tmp_path)


def test_sha256_helpers(tmp_path):
    assert sha256_text("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    path = tmp_path / "blob.bin"
    path.write_bytes(b"abc")
    assert sha256_file(path) == sha256_text("abc")


def test_json_and_jsonl_roundtrip(tmp_path):
    json_path = tmp_path / "nested" / "data.json"
    payload = {"bn": "বাংলা", "en": "English", "values": [1, 2, 3]}
    write_json(json_path, payload)
    assert read_json(json_path) == payload
    assert "বাংলা" in json_path.read_text(encoding="utf-8")

    jsonl_path = tmp_path / "nested" / "records.jsonl"
    records = [{"id": "1", "text": "বাংলা"}, {"id": "2", "text": "English"}]
    assert write_jsonl(jsonl_path, records) == 2
    assert read_jsonl(jsonl_path) == records
    assert list(iter_jsonl(jsonl_path)) == records


def test_iter_jsonl_skips_blank_lines_and_rejects_invalid(tmp_path):
    path = tmp_path / "lines.jsonl"
    path.write_text('{"a": 1}\n\n{"a": 2}\n', encoding="utf-8")
    assert read_jsonl(path) == [{"a": 1}, {"a": 2}]

    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"a": 1}\nnot-json\n', encoding="utf-8")
    with pytest.raises(ValueError, match="bad.jsonl"):
        read_jsonl(bad)


def test_utc_helpers_format():
    assert utc_now().endswith("Z")
    assert re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", utc_now())
    assert re.match(r"^\d{4}-\d{2}-\d{2}$", utc_today())
