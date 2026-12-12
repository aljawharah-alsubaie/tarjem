# ADR-001: Modular monolith API with a separate worker

## Status
Accepted

## Context
Tarjem receives audio, transcribes it (minutes of CPU/GPU work), summarizes it,
and answers questions. One developer builds it. It must be maintainable and
able to grow.

## Decision
- One backend codebase organized in modules (`api`, `asr`, `qa`, `summary`,
  `services`, `worker`), deployed as one image.
- The image runs in two roles: the **API** (fast HTTP requests) and the
  **worker** (slow transcription jobs), connected by a queue.

## Alternatives considered
- **Microservices** (separate auth, transcription, QA services): independent
  scaling, but much more operational work (networking, versioning, tracing)
  for no current benefit.
- **Everything inside the API process**: simplest, but a long transcription
  would block requests and a crash would lose work.

## Consequences
- Simple to develop, test and deploy.
- API and worker scale independently (`replicas` in Kubernetes).
- Module boundaries (for example the `SpeechEngine` interface) keep a future
  split into services possible.
