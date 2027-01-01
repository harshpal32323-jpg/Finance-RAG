# Retriever freeze

Frozen at: 2026-10-21 17:00

Questions q21 and later were written after this point and form the held-out test set.

| file | sha256 (first 16 characters) |
|---|---|
| retriever.py | c08660159fdfe558 |
| chunks.jsonl | 116e53a361177aee |
| development questions (q01-q20) | 6a7246696dcb08c5 |

Hybrid constants:
- RRF_K = 60
- UNSPECIFIED_WEIGHT = 1.25
- BIGRAM_WEIGHT = 4.0
- NARRATIVE_K_NO_BASIS = 5

Outcome: on the 11 held-out test questions, context recall was 0.82 for both bge_small and bge_base. The rule was not triggered, so bge_small is shipped.
