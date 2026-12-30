from __future__ import annotations

import copy
import json

from dataset.io_utils import sha256_text
from dataset.processors.clean import clean_records
from dataset.validators.dataset_validator import validate_dataset_records
from tests.helpers import make_source_text, raw_record_for_source

DATE = "2026-12-30"


def _jsonl_sha256(documents):
    payload = "".join(
        json.dumps(doc, ensure_ascii=False, sort_keys=True) + "\n" for doc in documents
    )
    return sha256_text(payload)


def _prepared_dataset(base_config, registry):
    records = []
    for variant, source in enumerate(registry.enabled()):
        text = make_source_text(source, variant=variant, words=60)
        records.append(raw_record_for_source(source, text, "doc-1"))
    documents, stats = clean_records(records, base_config, registry)
    documents = json.loads(json.dumps(documents))  # simulate JSONL round-trip
    documents_sha = _jsonl_sha256(documents)
    train = [doc for doc in documents if doc["split"] == "train"]
    validation = [doc for doc in documents if doc["split"] == "validation"]
    clean_manifest = {
        "date": DATE,
        "input_records": stats["input_records"],
        "kept_records": stats["kept_records"],
        "dropped_records": stats["dropped_records"],
        "drop_reasons": stats["drop_reasons"],
        "pii_redactions": stats["pii_redactions"],
        "documents_redacted": stats["documents_redacted"],
        "splits": stats["splits"],
        "languages": stats["languages"],
        "by_source": stats["by_source"],
        "records_sha256": documents_sha,
    }
    raw_manifest = {
        "date": DATE,
        "run_id": "2026-12-30T00:00:00Z",
        "total_records": len(records),
        "sources": [
            {
                "id": source.id,
                "status": "ok",
                "records": 1,
                "requests": 1,
            }
            for source in registry.enabled()
        ],
    }
    return {
        "documents": documents,
        "stats": stats,
        "documents_sha": documents_sha,
        "train": train,
        "validation": validation,
        "clean_manifest": clean_manifest,
        "raw_manifest": raw_manifest,
    }


def _validate(prepared, base_config, registry, **overrides):
    kwargs = dict(
        date=DATE,
        clean_manifest=prepared["clean_manifest"],
        raw_manifest=prepared["raw_manifest"],
        registry=registry,
        config=base_config,
        documents_sha256=prepared["documents_sha"],
        train_documents=prepared["train"],
        validation_documents=prepared["validation"],
        raw_dir=None,
    )
    kwargs.update(overrides)
    return validate_dataset_records(prepared["documents"], **kwargs)


def _checks(report):
    return {check["id"]: check["status"] for check in report["checks"]}


def test_valid_dataset_passes_all_checks(base_config, registry):
    prepared = _prepared_dataset(base_config, registry)
    report = _validate(prepared, base_config, registry)

    assert report["passed"] is True
    assert report["errors"] == []
    assert set(_checks(report).values()) == {"pass"}
    assert report["totals"]["documents"] == 4
    assert report["totals"]["characters"] > 0
    assert report["languages"]["bn"]["documents"] == 2
    assert report["languages"]["en"]["documents"] == 2
    assert sum(item["documents"] for item in report["sources"].values()) == 4
    assert report["splits"]["leakage_checked"] is True
    assert report["provenance"]["documents_sha256"] == prepared["documents_sha"]


def test_empty_dataset_fails_presence_and_coverage(base_config, registry):
    prepared = _prepared_dataset(base_config, registry)
    prepared["documents"] = []
    prepared["train"] = []
    prepared["validation"] = []
    prepared["clean_manifest"]["kept_records"] = 0
    prepared["clean_manifest"]["splits"] = {"train": 0, "validation": 0}
    report = _validate(prepared, base_config, registry)

    assert report["passed"] is False
    checks = _checks(report)
    assert checks["documents_present"] == "fail"
    assert checks["source_coverage"] == "fail"
    assert checks["language_distribution"] == "fail"


def test_tampered_derived_fields_are_detected(base_config, registry):
    prepared = _prepared_dataset(base_config, registry)
    doc = prepared["documents"][0]
    doc["char_count"] += 1
    doc["word_count"] += 1
    doc["content_hash"] = "0" * 64
    doc["simhash"] = "0" * 16
    report = _validate(prepared, base_config, registry)

    assert report["passed"] is False
    assert _checks(report)["derived_fields"] == "fail"
    assert _checks(report)["documents_checksum"] == "pass"


def test_missing_field_and_bad_types_are_detected(base_config, registry):
    prepared = _prepared_dataset(base_config, registry)
    del prepared["documents"][0]["license"]
    prepared["documents"][1]["char_count"] = "not-an-int"
    prepared["documents"][2]["simhash"] = "xyz"
    report = _validate(prepared, base_config, registry)

    assert report["passed"] is False
    assert _checks(report)["schema_fields"] == "fail"
    assert any("missing field 'license'" in error for error in report["errors"])


def test_duplicate_ids_and_hashes_are_detected(base_config, registry):
    prepared = _prepared_dataset(base_config, registry)
    prepared["documents"][1]["id"] = prepared["documents"][0]["id"]
    prepared["documents"][1]["content_hash"] = prepared["documents"][0]["content_hash"]
    report = _validate(prepared, base_config, registry)

    checks = _checks(report)
    assert checks["unique_ids"] == "fail"
    assert checks["unique_content_hashes"] == "fail"
    assert report["duplicates"]["duplicate_ids"] == 1
    assert report["duplicates"]["duplicate_content_hashes"] == 1


def test_train_validation_leakage_is_detected(base_config, registry):
    prepared = _prepared_dataset(base_config, registry)
    if not prepared["validation"]:
        # Force a document into validation for the test.
        doc = copy.deepcopy(prepared["documents"][0])
        doc["split"] = "validation"
        prepared["documents"][0] = doc
        prepared["train"] = [d for d in prepared["documents"] if d["split"] == "train"]
        prepared["validation"] = [doc]
        prepared["clean_manifest"]["splits"] = {
            "train": len(prepared["train"]),
            "validation": len(prepared["validation"]),
        }
    # Make validation contain a train document as well (leak).
    leaked = copy.deepcopy(prepared["train"][0])
    prepared["validation"].append(leaked)
    report = _validate(prepared, base_config, registry)

    assert _checks(report)["train_validation_leakage"] == "fail"
    assert any("leakage" in error for error in report["errors"])


def test_split_partition_mismatch_is_detected(base_config, registry):
    prepared = _prepared_dataset(base_config, registry)
    prepared["train"] = []
    report = _validate(prepared, base_config, registry)
    assert _checks(report)["train_validation_leakage"] == "fail"


def test_provenance_mismatch_is_detected(base_config, registry):
    prepared = _prepared_dataset(base_config, registry)
    prepared["documents"][0]["license"] = "WRONG-LICENSE"
    prepared["documents"][1]["attribution"] = ""
    report = _validate(prepared, base_config, registry)

    assert _checks(report)["source_provenance"] == "fail"
    assert any("license does not match registry" in error for error in report["errors"])


def test_missing_raw_manifest_and_bad_dates_are_detected(base_config, registry):
    prepared = _prepared_dataset(base_config, registry)
    report = _validate(prepared, base_config, registry, raw_manifest=None)
    assert _checks(report)["raw_provenance_checksums"] == "fail"

    bad_manifest = copy.deepcopy(prepared["raw_manifest"])
    bad_manifest["date"] = "2020-01-01"
    bad_manifest["sources"][0]["status"] = "failed"
    report = _validate(prepared, base_config, registry, raw_manifest=bad_manifest)
    assert _checks(report)["raw_provenance_checksums"] == "fail"


def test_filtering_metadata_mismatch_is_detected(base_config, registry):
    prepared = _prepared_dataset(base_config, registry)
    prepared["clean_manifest"]["kept_records"] = 999
    report = _validate(prepared, base_config, registry)

    assert _checks(report)["filtering_metadata"] == "fail"
    assert _checks(report)["documents_checksum"] == "fail"


def test_checksum_mismatch_is_detected(base_config, registry):
    prepared = _prepared_dataset(base_config, registry)
    report = _validate(prepared, base_config, registry, documents_sha256="f" * 64)
    assert _checks(report)["documents_checksum"] == "fail"


def test_language_consistency_mismatch_is_detected(base_config, registry):
    prepared = _prepared_dataset(base_config, registry)
    prepared["documents"][0]["detected_language"] = (
        "en" if prepared["documents"][0]["detected_language"] == "bn" else "bn"
    )
    report = _validate(prepared, base_config, registry)
    assert _checks(report)["language_consistency"] == "fail"
