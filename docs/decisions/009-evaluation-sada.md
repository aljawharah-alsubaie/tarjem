# ADR-009: Evaluate speech recognition on SADA with normalized WER

## Status
Accepted

## Context
The target users speak Saudi dialects. Generic benchmarks (mostly English or
Modern Standard Arabic) do not tell us how the system performs for them.

## Decision
- Use the SADA test split (SDAIA × Saudi Broadcasting Authority): human
  transcripts, dialect and environment labels per segment.
- Report corpus-level WER and CER, raw and normalized, overall, per dialect
  and per environment (`evaluation/sada_eval.py`).
- Normalization (`app/text/arabic.py`): remove diacritics and tatweel, unify
  alef/hamza forms, taa marbuta, alef maqsura, digits, punctuation.

## Consequences
- Results are comparable between model sizes and with published numbers only
  when the same normalization and split are used; reports state both.
- SADA is non-commercial (CC BY-NC-SA 4.0): suitable for evaluation and
  learning, not for training a commercial model.
