from __future__ import annotations

import copy

from dataset.reporting import render_dataset_card, render_markdown


def _report():
    return {
        "schema_version": 1,
        "dataset": "71-AI",
        "dataset_version": "71-ai-dataset-2026-12-30",
        "date": "2026-12-30",
        "generated_at": "2026-12-30T12:00:00Z",
        "documents_sha256": "a" * 64,
        "totals": {
            "documents": 10,
            "characters": 1000,
            "words": 200,
            "approx_tokens": 250,
            "approx_tokens_note": "Rough estimate.",
        },
        "languages": {
            "bn": {"documents": 5, "share": 0.5, "characters": 500},
            "en": {"documents": 5, "share": 0.5, "characters": 500},
        },
        "splits": {
            "train": {"documents": 9, "share": 0.9},
            "validation": {"documents": 1, "share": 0.1},
            "leakage_checked": True,
        },
        "sources": {
            "src-a": {
                "id": "src-a",
                "name": "Source A",
                "language": "bn",
                "license": "CC-BY-SA-4.0",
                "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
                "attribution": "Contributors A",
                "url": "https://example.org/a",
                "documents": 6,
                "characters": 600,
                "share_of_documents": 0.6,
            },
            "src-b": {
                "id": "src-b",
                "name": "Source B",
                "language": "en",
                "license": "ODC-BY-1.0",
                "license_url": "https://opendatacommons.org/licenses/by/1-0/",
                "attribution": "Contributors B",
                "url": "https://example.org/b",
                "documents": 4,
                "characters": 400,
                "share_of_documents": 0.4,
            },
        },
        "characters": {"min": 50, "max": 300, "mean": 100.0, "median": 95},
        "duplicates": {
            "duplicate_ids": 0,
            "duplicate_content_hashes": 0,
            "raw_exact_duplicates_removed": 2,
            "raw_near_duplicates_removed": 1,
        },
        "filtering": {
            "input_records": 13,
            "kept_records": 10,
            "dropped_records": 3,
            "drop_reasons": {"too_short": 3},
            "pii_redactions": {"email": 1, "phone": 2},
            "documents_redacted": 2,
            "by_source": {},
        },
        "collection": {
            "raw_manifest_date": "2026-12-30",
            "raw_total_records": 13,
            "raw_sources": [],
        },
        "validation": {
            "passed": False,
            "errors": ["documents_present: documents=0"],
            "warnings": ["some warning"],
            "checks": [
                {
                    "id": "documents_present",
                    "description": "Processed dataset contains at least one document",
                    "status": "fail",
                    "details": "documents=0 | pipe",
                },
                {
                    "id": "schema_fields",
                    "description": "Schema fields",
                    "status": "warn",
                    "details": "warning detail",
                },
                {
                    "id": "unique_ids",
                    "description": "IDs unique",
                    "status": "pass",
                    "details": "duplicate_ids=0",
                },
            ],
        },
        "provenance": {
            "documents_sha256": "a" * 64,
            "clean_manifest_sha256": "a" * 64,
            "raw_manifest": "run-1",
        },
        "reproducibility": {
            "config_sha256": "b" * 64,
            "registry_sha256": "c" * 64,
            "commands": ["python scripts/clean.py --date 2026-12-30"],
        },
    }


def test_render_markdown_contains_all_sections_and_statuses():
    markdown = render_markdown(_report())

    for heading in (
        "## Summary",
        "## Language distribution",
        "## Train / validation splits",
        "## Source breakdown",
        "## Filtering statistics",
        "## PII redaction",
        "## Duplicates",
        "## Document length (characters)",
        "## Validation checks",
        "## Reproducibility",
    ):
        assert heading in markdown
    assert "**Validation:** FAILED" in markdown
    assert "`src-a`" in markdown and "`src-b`" in markdown
    assert "| `src-a`<br>Source A" in markdown
    assert "| ↳ dropped: `too_short` | 3 |" in markdown
    assert "| `documents_present`" in markdown and "| FAIL |" in markdown
    assert "| WARN |" in markdown
    assert "| PASS |" in markdown
    assert "documents=0 \\| pipe" in markdown
    assert "- documents_present: documents=0" in markdown
    assert "- some warning" in markdown
    assert "python scripts/clean.py --date 2026-12-30" in markdown
    assert "**run**" in markdown
    assert "| Documents | 10 |" in markdown


def test_render_markdown_handles_no_leakage_check_and_empty_validation():
    report = copy.deepcopy(_report())
    report["splits"]["leakage_checked"] = False
    report["sources"] = []
    report["validation"]["errors"] = []
    report["validation"]["warnings"] = []
    report["validation"]["checks"] = []
    report["filtering"]["drop_reasons"] = {}
    markdown = render_markdown(report)
    assert "not run (no split files)" in markdown
    assert "**Errors:**" not in markdown
    assert "**Warnings:**" not in markdown
    assert "| Source | Language | License | Documents | Share | Characters |" in markdown


def test_render_dataset_card_lists_files_and_licenses():
    report = _report()
    report["validation"]["passed"] = True
    card = render_dataset_card(
        report,
        "71-ai-dataset-2026-12-30",
        ["documents.jsonl", "clean_manifest.json", "README.md", "checksums.sha256"],
    )
    assert "71-ai-dataset-2026-12-30" in card
    assert "PASSED" in card
    assert "CC-BY-SA-4.0" in card
    assert "ODC-BY-1.0" in card
    assert "Contributors A" in card
    assert "- `documents.jsonl`" in card
    assert "sha256sum -c checksums.sha256" in card
    assert "not the full final training corpus" in card
