# Tokenizer (Phase 5 — not started)

Planned scope:

- Custom BPE tokenizer trained only on the approved 71-AI dataset
  (`data/processed/<date>/train.jsonl`).
- Configuration in `configs/tokenizer.json`: vocabulary size, special tokens,
  padding strategy, NFC normalization.
- Bangla and English coverage, encode/decode round-trip tests, and a
  tokenization quality report.
- Versioned tokenizer files and documentation.

No pretrained tokenizer may be used for the primary tokenizer unless approved
as a separate experiment. `train.py` and `tokenizer-train.yml` are added when
this phase begins; no stub exists yet.
