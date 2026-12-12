# ADR-004: Redis + RQ job queue, with an inline mode

## Status
Accepted

## Context
Uploads must return immediately; transcription runs for minutes. Queued work
must survive API restarts, and workers must scale separately.

## Decision
- Production: the API pushes the job id to **Redis**; **RQ** workers process it
  (`app.worker.main`). Two automatic retries with back-off.
- Development on Windows: `QUEUE_MODE=inline` runs the pipeline in a
  background thread of the API, because RQ workers need `fork()`, which
  Windows lacks.
- Jobs are idempotent: a completed job is never processed twice.

## Alternatives considered
- **Celery**: more features (routing, beat, many brokers) but heavier to
  configure; not needed yet.
- **FastAPI BackgroundTasks only**: work is lost on restart and cannot scale.

## Consequences
- One more service (Redis) in production; it also backs rate limiting.
- The same pipeline code runs in both modes, so tests cover production logic.
