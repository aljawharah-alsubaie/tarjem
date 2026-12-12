# ADR-006: BM25 retrieval before embeddings

## Status
Accepted

## Context
Question answering needs to find the parts of a transcript related to the
question. Options: keyword ranking (BM25) or vector embeddings.

## Decision
Start with BM25 over normalized Arabic text with light prefix stemming
(`app/qa/retriever.py`), chunks of ~120 words with one-segment overlap.

## Why
- No model download, no GPU, no paid API; deterministic and testable.
- Works with Saudi dialect words as long as question and transcript use the
  same words, which is common for questions about a specific recording.
- Gives a measurable baseline on the golden set. On the demo set, adding
  prefix stemming raised the retrieval hit rate from 86% to 100%.

## Consequences
- Misses paraphrases (synonyms). Next step: add multilingual embeddings
  (for example via pgvector) and compare on the same golden set; keep the
  better one or combine both (hybrid search).
