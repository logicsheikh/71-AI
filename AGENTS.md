# AGENTS.md — Rules for Agents Working on 71-AI

71-AI is an independent Bangladeshi foundation language model project. Every
agent working in this repository must follow these rules. Read `PLAN.md` and
`README.md` before making changes.

## Non-negotiable rules

1. **Inspect before changing.** Read the existing repository, tests, and
   configs before editing. Never overwrite user work blindly.
2. **Implement one phase at a time.** Do not skip ahead when an earlier phase
   is not validated. Current phase status lives in `PLAN.md`.
3. **No fake implementations.** Do not add stub modules, placeholder success
   messages, fabricated metrics, or workflow steps that pretend to succeed.
   If a later phase is not implemented, leave it out until it is real.
4. **Test every major module.** Add or update tests in `tests/` for every
   behavior change, then run `python -m pytest`.
5. **Run tests after every meaningful change.** Report the exact commands run
   and their results honestly. A failing test must be reported, not hidden.
6. **Keep code modular, documented, and maintainable.** Small modules, type
   hints, docstrings on public functions, no dead code.
7. **Record reproducibility details.** Pin dependency versions, keep run
   configuration in `configs/*.json`, and record seeds and versions in
   manifests.
8. **Never download unapproved datasets.** Only registry sources that are
   enabled, legally permitted, and appropriately licensed may be collected.
   Record source name, URL, language, license, and collection date.
9. **Never use pretrained weights in the primary model.** The 71-AI model
   must be initialized from random weights only. Do not load, merge, distill,
   or reuse pretrained model weights, tokenizers, or embeddings in the primary
   model. Any pretrained comparison must be a clearly separate experiment and
   must not be the foundation of the model.
10. **No secrets in the repository.** Never hardcode tokens, credentials, or
    private data. Use GitHub Secrets and environment variables. Never print
    secrets in logs or commits.
11. **Update documentation.** When behavior, structure, or commands change,
    update `README.md`, `PLAN.md`, and module READMEs as appropriate.
12. **Report honestly.** State completed work, test results, and remaining
    tasks. Do not claim a phase is complete without evidence.

## Data handling rules

- Supported languages are Bangla (`bn`) and English (`en`).
- Respect source terms of service, robots policies, rate limits, and privacy
  requirements. Never bypass authentication, access controls, or paywalls.
- Never collect sensitive personal information. PII found in collected text
  must be redacted and the redaction counts recorded.
- Preserve license, attribution, and source URL metadata on every document and
  in every report.
- Keep raw and processed datasets out of Git (`data/` is gitignored). Commit
  only lightweight configuration, manifests, reports, and code. Publish large
  artifacts through GitHub Actions artifacts/releases or external storage.
- Keep evaluation datasets separate from training data.

## Repository layout

```
.github/workflows/   GitHub Actions automation (all manual runs use workflow_dispatch)
configs/             Configuration files (dataset.json, tokenizer.json, model-70m.json)
dataset/
  sources/           Source registry (registry.json) and loader
  collectors/        Fetch raw records from approved sources
  processors/        Normalization, PII redaction, language checks, cleaning
  validators/        Registry and dataset validation
  schemas/           JSON Schemas for registry and record formats
tokenizer/           Phase 5 — custom tokenizer (not started)
model/               Phase 6 — decoder-only Transformer (not started)
training/            Phase 7 — pretraining loop and checkpointing (not started)
evaluation/          Phase 8 — evaluation harness (not started)
scripts/             CLI entry points for pipeline stages
tests/               Pytest suite
reports/             Generated dataset statistics reports (committed)
```

## Commands

The dataset pipeline is Python standard library only; it needs no third-party
packages to run. Tests require pytest.

```bash
python scripts/validate_registry.py
python -m pytest
python scripts/collect.py --date 2026-12-30
python scripts/clean.py --date 2026-12-30
python scripts/validate_dataset.py --date 2026-12-30
python scripts/build_report.py --date 2026-12-30
python scripts/package_dataset.py --date 2026-12-30
```

On CPU-only machines everything above must remain runnable. Real model
pretraining will require GPU infrastructure (self-hosted runner or external
compute); CPU workflows must never pretend to perform full-scale pretraining.

## Workflow rules

- Every workflow supports `workflow_dispatch` and uses least-privilege
  `permissions`.
- Third-party actions are pinned to a reviewed commit SHA.
- Never hardcode tokens. Use `${{ secrets.* }}` or the automatic
  `GITHUB_TOKEN`.
- Upload logs, reports, and suitable artifacts; fail clearly when a required
  step fails; never commit datasets, checkpoints, or other large binaries.
- Do not add the tokenizer, pretraining, or release workflows until their
  scripts exist and are tested.

## Model and training rules (phases 5–10)

- Tokenizer: custom BPE trained on the approved dataset only; configurable
  vocabulary size; Bangla and English coverage; encode/decode tests.
- Architecture: decoder-only Transformer with causal self-attention, RoPE,
  RMSNorm, SwiGLU, residual connections, configurable vocab size and context
  length, next-token prediction objective. Initial target ≈70M parameters
  (`configs/model-70m.json`).
- Initialize all weights randomly (record the seed). Report parameter counts.
- Pretraining: loss/LR/tokens/time logging, resumable checkpoints including
  optimizer and scheduler state, periodic validation, mixed precision where
  hardware permits. Do not claim successful pretraining until a real run has
  completed and metrics are recorded.
- Evaluation: report train/validation loss, perplexity, benchmark methodology,
  known limitations, and failure examples. Keep evaluation data separate.
- Instruction tuning happens only after base pretraining, keeps the base
  checkpoint intact, and must never be presented as the base model.
- Releases include Safetensors weights, config, tokenizer, training config,
  dataset provenance summary, evaluation report, model card, usage examples,
  license, and limitations.
