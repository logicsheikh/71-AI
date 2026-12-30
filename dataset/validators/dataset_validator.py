"""Validation of cleaned dataset documents, provenance, and train/validation splits."""

from __future__ import annotations

import re
import statistics
from pathlib import Path
from typing import Any

from ..io_utils import sha256_file, sha256_text, utc_now
from ..processors.clean import count_words, simhash64
from ..sources.registry import Registry, Source

_SIMHASH_RE = re.compile(r"^[0-9a-f]{16}$")

REQUIRED_DOC_FIELDS: dict[str, type] = {
    "id": str,
    "source_id": str,
    "source_url": str,
    "language": str,
    "detected_language": str,
    "license": str,
    "license_url": str,
    "attribution": str,
    "title": str,
    "url": str,
    "text": str,
    "char_count": int,
    "word_count": int,
    "content_hash": str,
    "simhash": str,
    "split": str,
    "collected_at": str,
    "pii_redactions": dict,
}


def _field_type_ok(value: Any, expected: type) -> bool:
    if expected is int:
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, expected)


def _safe_int(value: Any) -> int:
    """Coerce a possibly malformed document field to int without crashing."""
    if isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return value
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _stats_for_languages(documents: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    total = len(documents)
    result: dict[str, dict[str, Any]] = {}
    for language in ("bn", "en"):
        subset = [doc for doc in documents if doc.get("language") == language]
        characters = sum(_safe_int(doc.get("char_count", 0)) for doc in subset)
        result[language] = {
            "documents": len(subset),
            "share": round(len(subset) / total, 4) if total else 0.0,
            "characters": characters,
        }
    return result


def validate_dataset_records(
    documents: list[dict[str, Any]],
    *,
    date: str,
    clean_manifest: dict[str, Any],
    raw_manifest: dict[str, Any] | None,
    registry: Registry,
    config: dict[str, Any],
    documents_sha256: str | None = None,
    train_documents: list[dict[str, Any]] | None = None,
    validation_documents: list[dict[str, Any]] | None = None,
    raw_dir: Path | None = None,
) -> dict[str, Any]:
    """Validate processed documents and return a full validation report."""
    checks: list[dict[str, Any]] = []
    errors: list[str] = []
    warnings: list[str] = []

    def add_check(
        check_id: str,
        description: str,
        passed: bool,
        details: str = "",
        *,
        level: str = "error",
    ) -> None:
        if passed:
            status = "pass"
        else:
            status = "fail" if level == "error" else "warn"
            target = errors if level == "error" else warnings
            target.append(f"{check_id}: {details}" if details else check_id)
        checks.append(
            {
                "id": check_id,
                "description": description,
                "status": status,
                "details": details,
            }
        )

    source_by_id: dict[str, Source] = {source.id: source for source in registry.sources}

    # 1. Presence
    add_check(
        "documents_present",
        "Processed dataset contains at least one document",
        len(documents) > 0,
        f"documents={len(documents)}",
    )

    # 2. Schema and derived field correctness
    schema_issues: list[str] = []
    derived_issues: list[str] = []
    for index, doc in enumerate(documents):
        if not isinstance(doc, dict):
            schema_issues.append(f"doc[{index}]: not an object")
            continue
        for field, expected in REQUIRED_DOC_FIELDS.items():
            if field not in doc:
                schema_issues.append(f"doc[{index}]: missing field '{field}'")
            elif not _field_type_ok(doc[field], expected):
                schema_issues.append(f"doc[{index}]: field '{field}' has wrong type")
        if not isinstance(doc.get("text"), str) or not doc.get("text", "").strip():
            schema_issues.append(f"doc[{index}]: empty text")
        if not str(doc.get("id", "")).strip():
            schema_issues.append(f"doc[{index}]: empty id")
        if not _SIMHASH_RE.match(str(doc.get("simhash", ""))):
            schema_issues.append(f"doc[{index}]: invalid simhash format")
        if isinstance(doc.get("text"), str) and isinstance(doc.get("char_count"), int):
            if doc["char_count"] != len(doc["text"]):
                derived_issues.append(f"doc[{index}]: char_count mismatch")
            if doc.get("word_count") != count_words(doc["text"]):
                derived_issues.append(f"doc[{index}]: word_count mismatch")
            if doc.get("content_hash") != sha256_text(doc["text"]):
                derived_issues.append(f"doc[{index}]: content_hash mismatch")
            if doc.get("simhash") != f"{simhash64(doc['text'], shingle_size=int((config.get('near_duplicate') or {}).get('shingle_size', 3))):016x}":
                derived_issues.append(f"doc[{index}]: simhash mismatch")
        if len(schema_issues) > 20 and len(derived_issues) > 20:
            break
    add_check(
        "schema_fields",
        "Every document has the required fields, types, and non-empty text",
        not schema_issues,
        "; ".join(schema_issues[:10]) or f"checked {len(documents)} documents",
    )
    add_check(
        "derived_fields",
        "char_count, word_count, content_hash, and simhash match document text",
        not derived_issues,
        "; ".join(derived_issues[:10]) or f"checked {len(documents)} documents",
    )

    # 3. Uniqueness
    ids = [str(doc.get("id", "")) for doc in documents]
    hashes = [str(doc.get("content_hash", "")) for doc in documents]
    duplicate_ids = len(ids) - len(set(ids))
    duplicate_hashes = len(hashes) - len(set(hashes))
    add_check(
        "unique_ids",
        "Document IDs are unique",
        duplicate_ids == 0,
        f"duplicate_ids={duplicate_ids}",
    )
    add_check(
        "unique_content_hashes",
        "Exact duplicate content hashes are absent from processed output",
        duplicate_hashes == 0,
        f"duplicate_content_hashes={duplicate_hashes}",
    )

    # 4. Clean manifest checksum/count consistency
    manifest_hash = str(clean_manifest.get("records_sha256", ""))
    count_matches = int(clean_manifest.get("kept_records", -1)) == len(documents)
    checksum_matches = (documents_sha256 is None or manifest_hash == documents_sha256)
    add_check(
        "documents_checksum",
        "Processed documents checksum and count match the clean manifest",
        bool(manifest_hash) and count_matches and checksum_matches,
        f"manifest_sha256={manifest_hash[:12]}... computed_sha256={(documents_sha256 or '')[:12]}... manifest_count={clean_manifest.get('kept_records')} documents={len(documents)}",
    )

    # 5. Length bounds
    min_chars = int(config["min_chars"])
    max_chars = int(config["max_chars"])
    length_issues = [
        doc.get("id")
        for doc in documents
        if not isinstance(doc.get("char_count"), int)
        or not min_chars <= doc["char_count"] <= max_chars
    ]
    add_check(
        "length_bounds",
        f"Every document length is within [{min_chars}, {max_chars}] characters",
        not length_issues,
        f"violations={len(length_issues)} sample={length_issues[:5]}",
    )

    # 6. Language distribution and consistency
    language_issues: list[str] = []
    for doc in documents:
        language = doc.get("language")
        if language not in ("bn", "en"):
            language_issues.append(f"{doc.get('id')}: unsupported language {language!r}")
        elif doc.get("detected_language") != language:
            language_issues.append(
                f"{doc.get('id')}: detected {doc.get('detected_language')!r} != declared {language!r}"
            )
    language_stats = _stats_for_languages(documents)
    required_languages = sorted({source.language for source in registry.enabled()})
    missing_languages = [lang for lang in required_languages if language_stats[lang]["documents"] == 0]
    add_check(
        "language_consistency",
        "Every document language is supported and matches script detection",
        not language_issues,
        f"violations={len(language_issues)} sample={language_issues[:5]}",
    )
    add_check(
        "language_distribution",
        "Every enabled source language is represented in the processed dataset",
        not missing_languages,
        f"required={required_languages} missing={missing_languages} distribution={language_stats}",
    )

    # 7. Splits and leakage
    split_issues: list[str] = []
    doc_hashes = set(hashes)
    for doc in documents:
        if doc.get("split") not in ("train", "validation"):
            split_issues.append(f"{doc.get('id')}: invalid split {doc.get('split')!r}")
    expected_splits = clean_manifest.get("splits") or {}
    actual_splits = {
        "train": sum(1 for doc in documents if doc.get("split") == "train"),
        "validation": sum(1 for doc in documents if doc.get("split") == "validation"),
    }
    for split_name in ("train", "validation"):
        if split_name in expected_splits and int(expected_splits[split_name]) != actual_splits[split_name]:
            split_issues.append(
                f"{split_name} count {actual_splits[split_name]} != manifest {expected_splits[split_name]}"
            )
    leakage_checked = train_documents is not None and validation_documents is not None
    leakage_count = 0
    if leakage_checked:
        train_hashes = {str(doc.get("content_hash")) for doc in train_documents or []}
        validation_hashes = {str(doc.get("content_hash")) for doc in validation_documents or []}
        train_ids = {str(doc.get("id")) for doc in train_documents or []}
        validation_ids = {str(doc.get("id")) for doc in validation_documents or []}
        leakage_count = len(train_hashes & validation_hashes) + len(train_ids & validation_ids)
        if leakage_count:
            split_issues.append(f"train/validation leakage: {leakage_count} shared ids/hashes")
        union_hashes = train_hashes | validation_hashes
        if union_hashes != doc_hashes:
            split_issues.append(
                f"split files do not partition documents: union={len(union_hashes)} documents={len(doc_hashes)}"
            )
        if (train_documents or []) != [
            doc for doc in documents if doc.get("split") == "train"
        ]:
            split_issues.append("train.jsonl content does not match split=train records")
        if (validation_documents or []) != [
            doc for doc in documents if doc.get("split") == "validation"
        ]:
            split_issues.append("validation.jsonl content does not match split=validation records")
    add_check(
        "train_validation_leakage",
        "Train and validation splits do not overlap and partition the dataset",
        not split_issues,
        "; ".join(split_issues[:10])
        or f"train={actual_splits['train']} validation={actual_splits['validation']} leakage_checked={leakage_checked}",
    )

    # 8. Provenance, licensing, source coverage
    provenance_issues: list[str] = []
    present_sources: set[str] = set()
    for doc in documents:
        source_id = str(doc.get("source_id", ""))
        present_sources.add(source_id)
        source = source_by_id.get(source_id)
        if source is None:
            provenance_issues.append(f"{doc.get('id')}: unknown source_id {source_id!r}")
            continue
        expected_fields = {
            "language": source.language,
            "license": source.license,
            "license_url": source.license_url,
            "attribution": source.attribution,
            "source_url": source.url,
        }
        for field, expected in expected_fields.items():
            if doc.get(field) != expected:
                provenance_issues.append(
                    f"{doc.get('id')}: {field} does not match registry for {source_id}"
                )
        if not str(doc.get("url", "")).strip():
            provenance_issues.append(f"{doc.get('id')}: missing url")
        if not str(doc.get("collected_at", "")).strip():
            provenance_issues.append(f"{doc.get('id')}: missing collected_at")
    enabled_sources = registry.enabled()
    missing_sources = sorted({source.id for source in enabled_sources} - present_sources)
    add_check(
        "source_provenance",
        "Every document preserves registry license, attribution, and source metadata",
        not provenance_issues,
        "; ".join(provenance_issues[:10]) or f"checked {len(documents)} documents",
    )
    add_check(
        "source_coverage",
        "Every enabled registry source contributed at least one document",
        not missing_sources,
        f"missing={missing_sources}",
    )

    # 9. Raw manifest and raw file checksums
    raw_issues: list[str] = []
    if raw_manifest is None:
        raw_issues.append("raw manifest is missing")
    else:
        if raw_manifest.get("date") != date:
            raw_issues.append(f"raw manifest date {raw_manifest.get('date')!r} != {date!r}")
        if clean_manifest.get("date") != date:
            raw_issues.append(f"clean manifest date {clean_manifest.get('date')!r} != {date!r}")
        raw_sources = raw_manifest.get("sources") or []
        for raw_source in raw_sources:
            source_id = raw_source.get("id")
            if raw_source.get("status") == "failed":
                raw_issues.append(f"source {source_id} failed during collection")
            if raw_dir is not None:
                raw_file = raw_dir / f"{source_id}.jsonl"
                if not raw_file.exists():
                    raw_issues.append(f"raw file missing for {source_id}")
                elif sha256_file(raw_file) != raw_source.get("raw_sha256"):
                    raw_issues.append(f"raw file checksum mismatch for {source_id}")
        if raw_dir is not None:
            if not (raw_manifest.get("sources")):
                raw_issues.append("raw manifest has no sources")
    add_check(
        "raw_provenance_checksums",
        "Raw collection manifest is present, dated correctly, and raw file checksums match",
        not raw_issues,
        "; ".join(raw_issues[:10]) or "raw files verified"
        if raw_dir is not None
        else "; ".join(raw_issues[:10]) or "manifest-only check",
    )

    # 10. Filtering statistics present
    filtering_ok = all(
        key in clean_manifest
        for key in ("input_records", "kept_records", "dropped_records", "drop_reasons")
    ) and int(clean_manifest.get("kept_records", -1)) == len(documents)
    add_check(
        "filtering_metadata",
        "Clean manifest records filtering statistics consistent with output",
        filtering_ok,
        f"input={clean_manifest.get('input_records')} kept={clean_manifest.get('kept_records')} dropped={clean_manifest.get('dropped_records')}",
    )

    characters = [
        doc["char_count"]
        for doc in documents
        if isinstance(doc.get("char_count"), int) and not isinstance(doc.get("char_count"), bool)
    ]
    total_characters = sum(_safe_int(doc.get("char_count", 0)) for doc in documents)
    total_words = sum(_safe_int(doc.get("word_count", 0)) for doc in documents)
    source_stats: dict[str, dict[str, Any]] = {}
    for source in registry.sources:
        subset = [doc for doc in documents if doc.get("source_id") == source.id]
        source_stats[source.id] = {
            "id": source.id,
            "name": source.name,
            "language": source.language,
            "license": source.license,
            "license_url": source.license_url,
            "attribution": source.attribution,
            "url": source.url,
            "documents": len(subset),
            "characters": sum(_safe_int(doc.get("char_count", 0)) for doc in subset),
            "share_of_documents": round(len(subset) / len(documents), 4) if documents else 0.0,
        }

    report: dict[str, Any] = {
        "schema_version": 1,
        "dataset": "71-AI",
        "dataset_version": f"71-ai-dataset-{date}",
        "date": date,
        "generated_at": utc_now(),
        "passed": not errors,
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
        "totals": {
            "documents": len(documents),
            "characters": total_characters,
            "words": total_words,
            "approx_tokens": total_characters // 4,
            "approx_tokens_note": "Rough character/4 estimate only; the custom tokenizer is trained in Phase 5.",
        },
        "languages": language_stats,
        "splits": {
            "train": {
                "documents": actual_splits["train"],
                "share": round(actual_splits["train"] / len(documents), 4) if documents else 0.0,
            },
            "validation": {
                "documents": actual_splits["validation"],
                "share": round(actual_splits["validation"] / len(documents), 4) if documents else 0.0,
            },
            "leakage_checked": leakage_checked,
        },
        "sources": source_stats,
        "characters": {
            "min": min(characters) if characters else 0,
            "max": max(characters) if characters else 0,
            "mean": round(statistics.fmean(characters), 2) if characters else 0.0,
            "median": statistics.median(characters) if characters else 0,
        },
        "duplicates": {
            "duplicate_ids": duplicate_ids,
            "duplicate_content_hashes": duplicate_hashes,
            "raw_exact_duplicates_removed": int((clean_manifest.get("drop_reasons") or {}).get("exact_duplicate", 0)),
            "raw_near_duplicates_removed": int((clean_manifest.get("drop_reasons") or {}).get("near_duplicate", 0)),
        },
        "filtering": {
            "input_records": clean_manifest.get("input_records", 0),
            "kept_records": clean_manifest.get("kept_records", 0),
            "dropped_records": clean_manifest.get("dropped_records", 0),
            "drop_reasons": clean_manifest.get("drop_reasons", {}),
            "pii_redactions": clean_manifest.get("pii_redactions", {"email": 0, "phone": 0}),
            "documents_redacted": clean_manifest.get("documents_redacted", 0),
            "by_source": clean_manifest.get("by_source", {}),
        },
        "collection": {
            "raw_manifest_date": (raw_manifest or {}).get("date"),
            "raw_total_records": (raw_manifest or {}).get("total_records"),
            "raw_sources": [
                {
                    "id": item.get("id"),
                    "status": item.get("status"),
                    "records": item.get("records"),
                    "requests": item.get("requests"),
                }
                for item in ((raw_manifest or {}).get("sources") or [])
            ],
        },
        "provenance": {
            "documents_sha256": documents_sha256 or manifest_hash,
            "clean_manifest_sha256": clean_manifest.get("records_sha256"),
            "raw_manifest": (raw_manifest or {}).get("run_id"),
        },
    }
    return report
