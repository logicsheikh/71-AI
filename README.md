# 71-AI

**Intelligence Born in Bangladesh**

71-AI is an independent Bangladeshi foundation language model project: a
Bangla + English language model trained entirely from randomly initialized
weights, with no pretrained weights, tokenizers, or embeddings in the primary
model.

The project is built one validated phase at a time. See [`PLAN.md`](PLAN.md)
for the full roadmap and current status, and [`AGENTS.md`](AGENTS.md) for the
rules every contributor and agent must follow.

## Current status

| Phase | Description | Status |
| --- | --- | --- |
| 1 | Repository foundation, configs, tests, CI | Complete |
| 2 | Dataset collection (source registry + collector) | Implemented + workflow validated |
| 3 | Dataset cleaning and processing | Implemented + workflow validated |
| 4 | Dataset validation, report, release packaging | Validation + report validated; release packaging implemented |
| 5 | Custom tokenizer | Not started |
| 6 | ≈70M decoder-only Transformer | Not started |
| 7 | Pretraining pipeline | Not started |
| 8 | Evaluation | Not started |
| 9 | Instruction tuning | Not started |
| 10 | Model release | Not started |

## Dataset pipeline

The dataset pipeline uses only the Python standard library (pytest is needed
for tests). It collects small, licensed slices from approved public sources,
cleans them, validates them, and writes a reproducible statistics report.

Data directories (`data/`, `dist/`) are gitignored; committed outputs are
configuration, code, and lightweight reports (`reports/`).

```bash
# 1. Validate the source registry
python scripts/validate_registry.py

# 2. Collect raw records for a UTC date label (defaults to today)
python scripts/collect.py

# 3. Clean + normalize + deduplicate + split
python scripts/clean.py

# 4. Validate and write validation report
python scripts/validate_dataset.py

# 5. Build the Markdown/JSON statistics report
python scripts/build_report.py

# 6. Package a validated, versioned dataset release (optional)
python scripts/package_dataset.py
```

All scripts accept `--date YYYY-MM-DD` and `--config PATH`. `collect.py` and
`clean.py` accept filters (`--sources`, `--limit`).

### Approved sources

Sources are declared in [`dataset/sources/registry.json`](dataset/sources/registry.json)
with language, license, attribution, terms URL, and collector parameters.
Initial approved sources are small row slices from:

- Bengali Wikipedia (Wikimedia dump subset) — `CC-BY-SA-4.0`
- English Wikipedia (Wikimedia dump subset) — `CC-BY-SA-4.0`
- FineWeb-2 Bengali (`ben_Beng`) — `ODC-BY-1.0`
- FineWeb-2 English (`eng_Latn`) — `ODC-BY-1.0`

Only add sources that are legally permitted and appropriately licensed. Never
bypass authentication, access controls, or paywalls.

## GitHub Actions

Every workflow supports manual `workflow_dispatch` and uses pinned action
SHAs and least-privilege permissions.

| Workflow | Purpose |
| --- | --- |
| `tests.yml` | Validate registry and run pytest on push/PR |
| `dataset-collect.yml` | Collect approved sources, upload `raw-dataset` artifact |
| `dataset-clean.yml` | Clean (using an existing raw artifact or fresh collection) |
| `dataset-validate.yml` | Validate, build report, commit updated report |
| `dataset-release.yml` | Validate, package, and publish a dataset GitHub release |

## Latest dataset report

The latest generated report is checked in at
[`reports/dataset_stats.md`](reports/dataset_stats.md).

## Tests

```bash
python -m pytest
```

## License

License for code and model release will be documented before the first public
release. Dataset artifacts remain under the licenses of their respective
sources (see source registry and reports).
