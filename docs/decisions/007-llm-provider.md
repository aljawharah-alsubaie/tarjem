# ADR-007: Any OpenAI-compatible LLM, optional

## Status
Accepted

## Context
Summaries and fluent answers need a language model. Providers change quickly
in price and quality; some users cannot send data to an external API.

## Decision
- One small client for the OpenAI-compatible chat API (`app/llm/client.py`),
  configured with `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`. Works with hosted
  providers and with a local server (Ollama, vLLM).
- Retries with exponential back-off on 429/5xx and network errors.
- No LLM configured, or LLM failing: extractive fallback (best matching
  passages, top sentences). The system degrades instead of breaking.
- Prompts restrict answers to the retrieved passages and require citations
  `[n]`; "not found" is an explicit, allowed answer.

## Consequences
- No vendor lock-in; easy to compare models.
- Every answer records `answered_by`, so quality can be tracked per model.
