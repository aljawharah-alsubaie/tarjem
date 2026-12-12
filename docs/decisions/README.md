# Architecture Decision Records

Each file records one decision: the context, what we chose, the alternatives,
and the consequences. When a decision changes, add a new record that
supersedes the old one instead of editing history.

| # | Decision | Status |
|---|---|---|
| [001](001-modular-monolith.md) | Modular monolith API + separate worker | Accepted |
| [002](002-pin-pyav.md) | Pin PyAV below 15 | Accepted |
| [003](003-compute-strategy.md) | CPU for development, Kaggle GPU for evaluation | Accepted |
| [004](004-job-queue.md) | Redis + RQ queue, with an inline mode for Windows | Accepted |
| [005](005-object-storage.md) | S3-compatible storage (MinIO), local folder for development | Accepted |
| [006](006-retrieval-bm25.md) | BM25 retrieval before embeddings | Accepted |
| [007](007-llm-provider.md) | Any OpenAI-compatible LLM, optional, with extractive fallback | Accepted |
| [008](008-authentication.md) | JWT for people, hashed API keys for programs | Accepted |
| [009](009-evaluation-sada.md) | Evaluate on SADA with normalized WER | Accepted |
| [010](010-bilingual.md) | Arabic and English for recordings, questions and interface | Accepted |
