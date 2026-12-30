# 71-AI — Project Development Plan

**Project:** 71-AI
**Tagline:** Intelligence Born in Bangladesh
**Mission:** Build an independent Bangladeshi foundation language model trained
entirely from randomly initialized weights.

## 1. Core Objectives

Build a language model that:

- Supports Bangla and English.
- Uses no pretrained model weights.
- Starts with an initial target of approximately 70 million parameters.
- Uses a custom tokenizer and Transformer architecture.
- Has a reproducible data preparation and training pipeline.
- Uses GitHub Actions to orchestrate development workflows.
- Can be evaluated, documented, versioned, and released independently.

**Important:** Training from scratch means initializing all model weights
randomly. Do not load, merge, distill, or reuse pretrained model weights.

## 2. Technology Stack

- Language: Python
- Deep learning: PyTorch
- Tokenizer: Hugging Face Tokenizers
- Model format: Safetensors
- Data processing: Datasets, PyArrow
- Testing: Pytest
- Automation: GitHub Actions
- Configuration: JSON/YAML
- Model and dataset hosting: Hugging Face Hub (optional)

Dependencies are pinned in `requirements.txt`. The dataset pipeline itself is
standard-library only so it can run on CPU-only machines without installing
the deep-learning stack.

## 3. Repository Structure

```
71-AI/
├── .github/
│   └── workflows/
│       ├── tests.yml
│       ├── dataset-collect.yml
│       ├── dataset-clean.yml
│       ├── dataset-validate.yml
│       ├── dataset-release.yml
│       ├── tokenizer-train.yml      # added in Phase 5
│       ├── model-pretrain.yml       # added in Phase 7
│       ├── model-evaluate.yml       # added in Phase 8
│       └── model-release.yml        # added in Phase 10
├── configs/
│   ├── dataset.json
│   ├── tokenizer.json
│   └── model-70m.json
├── dataset/
│   ├── sources/                     # registry.json + loader
│   ├── collectors/                  # source collectors
│   ├── processors/                  # cleaning + normalization
│   ├── validators/                  # registry + dataset validation
│   └── schemas/                     # JSON Schemas
├── tokenizer/
│   ├── train.py                     # Phase 5
│   └── README.md
├── model/
│   ├── config.py                    # Phase 6
│   ├── model.py
│   ├── attention.py
│   ├── layers.py
│   └── README.md
├── training/
│   ├── pretrain.py                  # Phase 7
│   ├── checkpoint.py
│   └── utils.py
├── evaluation/
│   ├── evaluate.py                  # Phase 8
│   └── benchmarks/
├── scripts/
├── tests/
├── AGENTS.md
├── PLAN.md
├── README.md
└── requirements.txt
```

Later-phase files are added with their phase. They are deliberately not
created as stubs.

## 4. Development Phases

### Phase 1 — Repository Foundation — **complete**

- Create all directories and initial files.
- Write `AGENTS.md` with development rules.
- Configure dependencies and project metadata.
- Add logging, error handling, and configuration loading.
- Set up automated tests and GitHub Actions.
- Ensure the project can run on a CPU-only machine for basic tests.

**Deliverable:** A working, testable repository foundation.

### Phase 2 — Dataset Collection — **implemented and validated on GitHub Actions**

- Registry of data sources recording name, URL, language, license, and
  collection date.
- Support Bangla and English text; collect only legally permitted,
  appropriately licensed data.
- Respect source terms, robots policies, rate limits, and privacy.
- Never bypass authentication, access controls, or paywalls.
- Avoid collecting sensitive personal information.
- Source registry, collection scripts, dataset schemas, collection logs, and
  dataset metadata.

**Deliverable:** Reproducible raw dataset collection.

### Phase 3 — Dataset Cleaning and Processing — **implemented and validated on GitHub Actions**

- Unicode normalization for Bangla (NFC) and encoding checks.
- Script-based language identification for Bangla and English.
- Exact and near-duplicate removal (SimHash over word shingles).
- Empty and corrupted text removal; low-quality content filtering.
- PII detection and redaction (emails, Bangladeshi phone numbers).
- Document length filtering.
- Train/validation splitting without leakage.
- Preserve source attribution and licensing metadata.

**Deliverable:** Clean, structured Bangla-English dataset.

### Phase 4 — Dataset Validation and Release — **validation + report validated on GitHub Actions; release packaging implemented**

- Automated checks for schema correctness, language distribution, duplicate
  rates, missing values, document length distribution, train/validation
  leakage, licensing/provenance metadata, and checksums.
- Dataset report with total documents, tokens/characters, Bangla/English
  distribution, filtering statistics, source breakdown, dataset version, and
  checksum.
- Versioned release packaging (`dataset-release.yml`).

**Deliverable:** Validated, versioned dataset ready for tokenizer training.

### Phase 5 — Custom Tokenizer — *not started*

- Custom BPE tokenizer trained on the approved dataset.
- Special tokens and padding strategy; Bangla and English coverage;
  configurable vocabulary size.
- Encoding/decoding tests and tokenization quality report.
- No pretrained tokenizer unless explicitly approved as a separate experiment.

**Deliverable:** Versioned tokenizer files and documentation.

### Phase 6 — Model Architecture — *not started*

- Decoder-only Transformer: causal self-attention, RoPE, RMSNorm, SwiGLU,
  residual connections, configurable vocabulary and context length,
  next-token prediction objective.
- ≈70M parameters (see `configs/model-70m.json`).
- Random initialization, parameter count reporting, CPU/CUDA support,
  architecture and shape tests.

**Deliverable:** Tested 71-AI model architecture.

### Phase 7 — Pretraining — *not started*

- Train only on approved data with next-token prediction.
- Configurable batch size and sequence length; mixed precision where
  hardware permits.
- Checkpoints, resume support including optimizer/scheduler state, periodic
  validation.
- Log loss, learning rate, tokens processed, training time; record seeds.
- Do not claim successful pretraining until a real run has completed and its
  metrics are recorded.

**Deliverable:** First independently pretrained 71-AI checkpoint.

### Phase 8 — Evaluation — *not started*

- Evaluate Bangla/English generation, text completion, basic reasoning,
  arithmetic/mathematics, general knowledge, and experimental code generation.
- Report train/validation loss, perplexity, methodology, limitations, and
  failure examples. Keep evaluation data separate from training data.

**Deliverable:** Reproducible evaluation report.

### Phase 9 — Instruction Tuning — *not started*

- After successful base pretraining: legally sourced instruction dataset,
  supervised fine-tuning, preserve base checkpoint, evaluate, document.
- Never present an instruction-tuned model as the base model.

**Deliverable:** Optional 71-AI-Instruct checkpoint.

### Phase 10 — Model Release — *not started*

- Safetensors weights, config, tokenizer, training config, dataset provenance,
  evaluation report, model card, usage examples, license, limitations.
- Release only after validation. Never upload secrets, private data, or
  unauthorized datasets.

**Deliverable:** Versioned public model release.

## 5. GitHub Actions Automation

Each workflow supports `workflow_dispatch`.

| Workflow | Responsibility | Status |
| --- | --- | --- |
| `tests.yml` | Registry validation + pytest suite | implemented |
| `dataset-collect.yml` | Collect approved source data | implemented |
| `dataset-clean.yml` | Normalize and clean data | implemented |
| `dataset-validate.yml` | Validate dataset quality, build report | implemented |
| `dataset-release.yml` | Package and publish dataset | implemented |
| `tokenizer-train.yml` | Train and test tokenizer | Phase 5 |
| `model-pretrain.yml` | Run model pretraining | Phase 7 |
| `model-evaluate.yml` | Evaluate checkpoints | Phase 8 |
| `model-release.yml` | Package and publish model | Phase 10 |

Workflow requirements: least-privilege permissions, pinned action SHAs, no
hardcoded credentials, GitHub Secrets for credentials, uploaded logs/reports/
artifacts, clear failures, resumable jobs where practical, no large datasets or
checkpoints committed to Git.

**Hardware limitation:** Standard GitHub-hosted runners are not intended for
large-scale GPU pretraining. Use self-hosted GPU runners or external compute.
CPU workflows must never pretend to perform full-scale pretraining.

## 6. Development Rules for the Agent

See `AGENTS.md`.

## 7. Compute and Storage Strategy

- Source code and lightweight configuration live in Git.
- Large datasets and checkpoints live in artifacts, external storage, or the
  Hugging Face Hub.
- GitHub Actions handles orchestration, validation, and lightweight tests.
- GPU-capable infrastructure performs actual pretraining.
- Checkpoints are resumable and versioned; hardware and configs are recorded.

## 8. Initial Milestones

1. Repository structure and `AGENTS.md`.
2. Dataset schema and approved source registry.
3. Dataset collection pipeline.
4. Dataset cleaning pipeline.
5. Dataset validation and reports.
6. Dataset versioning and release.
7. Custom tokenizer.
8. 70M model architecture.
9. Pretraining pipeline.
10. Evaluation and model release.

Do not skip ahead when earlier phases are not validated.

## 9. Definition of Success

The first milestone is complete when:

- The repository structure exists.
- The agent rules are documented.
- Dataset collection, cleaning, and validation workflows run.
- Tests pass.
- A reproducible dataset report is generated.

The first model milestone is complete only when:

- The custom tokenizer is trained.
- The model is initialized from scratch.
- Real pretraining has completed.
- Checkpoints can be resumed.
- Evaluation results are recorded.

**Final mission:** Build 71-AI as an independently developed Bangladeshi
foundation language model, with transparent data provenance, reproducible
training, and honest evaluation.

## 10. Progress Log

- **2026-12-30** — Repository created. Phase 1 foundation, Phase 2 source
  registry + collector, Phase 3 cleaning pipeline, and Phase 4 validation +
  report implemented with tests.
- **2026-12-30** — First live GitHub Actions runs succeeded: `tests.yml`
  passed, `dataset-collect.yml` and `dataset-clean.yml` produced artifacts,
  and `dataset-validate.yml` validated the dataset and committed the first
  dataset statistics report (78 documents from 80 collected records, 39 bn /
  39 en). Dataset release publishing has not been run yet.
