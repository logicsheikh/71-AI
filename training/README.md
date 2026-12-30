# Training (Phase 7 — not started)

Planned scope:

- Reproducible pretraining loop on approved dataset only, next-token
  prediction objective.
- Configurable batch size, sequence length, gradient accumulation, and mixed
  precision where hardware permits.
- Resumable checkpoints including model, optimizer, scheduler, and RNG state.
- Logging of loss, learning rate, tokens processed, and training time.
- Periodic validation on the held-out split.
- Recorded configuration, seeds, hardware, and dependency versions.

Modules planned: `pretrain.py`, `checkpoint.py`, `utils.py`. Full-scale
pretraining requires GPU infrastructure (self-hosted runner or external
compute); standard GitHub-hosted CPU runners must never pretend to perform it.

No training code exists yet; no stub exists yet.
