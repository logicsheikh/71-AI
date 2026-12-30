# Model (Phase 6 — not started)

Planned scope:

- Decoder-only Transformer implemented in PyTorch.
- Causal self-attention, RoPE positional embeddings, RMSNorm, SwiGLU
  feed-forward layers, residual connections.
- Configurable vocabulary size and context length; next-token prediction
  objective.
- Target ≈70M parameters for the initial model, configured in
  `configs/model-70m.json` (vocab 32000, hidden 640, 10 layers, SwiGLU 1792,
  tied embeddings).
- All weights initialized randomly (recorded seed); no pretrained weights.
- Parameter count reporting and architecture/shape tests.

Modules planned: `config.py`, `model.py`, `attention.py`, `layers.py`. They are
added during Phase 6; no stubs exist yet.
