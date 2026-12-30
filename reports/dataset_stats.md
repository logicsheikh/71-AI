# 71-AI Dataset Statistics Report — 71-ai-dataset-2026-12-30

- **Dataset:** 71-AI
- **Version:** `71-ai-dataset-2026-12-30`
- **Collection date (UTC):** 2026-12-30
- **Report generated (UTC):** 2026-12-30T14:38:28Z
- **Validation:** PASSED
- **Documents SHA-256:** `fb2cd35ea359126e6143c72e8f752d641e10a6d717bffbca0a969b05a0f4a3b2`

## Summary

| Metric | Value |
| --- | ---: |
| Documents | 78 |
| Characters | 1,167,892 |
| Words | 178,992 |
| Approx. tokens (chars / 4) | 291,973 |
| Raw records collected | 80 |
| Records dropped during cleaning | 2 |

> Token count is a rough estimate (`Rough character/4 estimate only; the custom tokenizer is trained in Phase 5.`). Exact token counts will be reported after the custom tokenizer is trained in Phase 5.

## Language distribution

| Language | Documents | Share | Characters |
| --- | ---: | ---: | ---: |
| `bn` | 39 | 50.0% | 535,179 |
| `en` | 39 | 50.0% | 632,713 |

## Train / validation splits

| Split | Documents | Share |
| --- | ---: | ---: |
| train | 74 | 94.9% |
| validation | 4 | 5.1% |

Leakage check across split files: **run**. Splits are assigned deterministically from the content hash with the seed in `configs/dataset.json`.

## Source breakdown

| Source | Language | License | Documents | Share | Characters |
| --- | --- | --- | ---: | ---: | ---: |
| `hf-fineweb-en`<br>FineWeb English (sample-10BT) | `en` | ODC-BY-1.0 | 20 | 25.6% | 41,832 |
| `hf-fineweb2-bn`<br>FineWeb-2 Bengali (ben_Beng) | `bn` | ODC-BY-1.0 | 20 | 25.6% | 78,706 |
| `hf-wikipedia-bn`<br>Bengali Wikipedia (Wikimedia dump subset via Hugging Face) | `bn` | CC-BY-SA-4.0 | 19 | 24.4% | 456,473 |
| `hf-wikipedia-en`<br>English Wikipedia (Wikimedia dump subset via Hugging Face) | `en` | CC-BY-SA-4.0 | 19 | 24.4% | 590,881 |

Attribution and license URLs for each source are recorded in `dataset/sources/registry.json` and on every processed document.

## Filtering statistics

| Stage / reason | Records |
| --- | ---: |
| Input records | 80 |
| Kept documents | 78 |
| Dropped (total) | 2 |
| ↳ dropped: `low_diversity` | 1 |
| ↳ dropped: `too_short` | 1 |

## PII redaction

- Documents with redactions: **1**
- Email addresses redacted: **1**
- Phone numbers redacted: **0**

## Duplicates

- Exact duplicates removed during cleaning: **0**
- Near duplicates removed during cleaning: **0**
- Duplicate content hashes in processed output: **0**
- Duplicate IDs in processed output: **0**

## Document length (characters)

| Min | Median | Mean | Max |
| ---: | ---: | ---: | ---: |
| 321 | 4,513 | 14972.97 | 82,897 |

## Validation checks

| Check | Status | Details |
| --- | --- | --- |
| `documents_present` — Processed dataset contains at least one document | PASS | documents=78 |
| `schema_fields` — Every document has the required fields, types, and non-empty text | PASS | checked 78 documents |
| `derived_fields` — char_count, word_count, content_hash, and simhash match document text | PASS | checked 78 documents |
| `unique_ids` — Document IDs are unique | PASS | duplicate_ids=0 |
| `unique_content_hashes` — Exact duplicate content hashes are absent from processed output | PASS | duplicate_content_hashes=0 |
| `documents_checksum` — Processed documents checksum and count match the clean manifest | PASS | manifest_sha256=fb2cd35ea359... computed_sha256=fb2cd35ea359... manifest_count=78 documents=78 |
| `length_bounds` — Every document length is within [200, 500000] characters | PASS | violations=0 sample=[] |
| `language_consistency` — Every document language is supported and matches script detection | PASS | violations=0 sample=[] |
| `language_distribution` — Every enabled source language is represented in the processed dataset | PASS | required=['bn', 'en'] missing=[] distribution={'bn': {'documents': 39, 'share': 0.5, 'characters': 535179}, 'en': {'documents': 39, 'share': 0.5, 'characters': 632713}} |
| `train_validation_leakage` — Train and validation splits do not overlap and partition the dataset | PASS | train=74 validation=4 leakage_checked=True |
| `source_provenance` — Every document preserves registry license, attribution, and source metadata | PASS | checked 78 documents |
| `source_coverage` — Every enabled registry source contributed at least one document | PASS | missing=[] |
| `raw_provenance_checksums` — Raw collection manifest is present, dated correctly, and raw file checksums match | PASS | raw files verified |
| `filtering_metadata` — Clean manifest records filtering statistics consistent with output | PASS | input=80 kept=78 dropped=2 |

## Reproducibility

- Registry SHA-256: `566799eb800c09b711344296a75e9f0ac5de0eac8dd702ddad2fdbc52ff90199`
- Config SHA-256: `2313be646e2deb3f03c3116964228d4f2e1fa75005ca4b7d78c16f38bb79debe`
- Raw collection run ID: `2026-12-30T2026-12-30T14:38:23Z`
- Commands:

```bash
python scripts/validate_registry.py
python scripts/collect.py --date 2026-12-30
python scripts/clean.py --date 2026-12-30
python scripts/validate_dataset.py --date 2026-12-30
python scripts/build_report.py --date 2026-12-30
```

---

This report is generated from `data/processed/<date>/validation_report.json` and `data/processed/<date>/clean_manifest.json` by `scripts/build_report.py`. Raw and processed datasets are stored as workflow artifacts, not in Git.
