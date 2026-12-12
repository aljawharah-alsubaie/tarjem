# Architecture

## Components

```mermaid
flowchart LR
    user([User / browser]) --> fe[Frontend<br/>Next.js]
    script([Script / other service]) -->|X-API-Key| api
    fe -->|REST + JWT| api[API<br/>FastAPI]
    api --> db[(PostgreSQL)]
    api --> s3[(Object storage<br/>MinIO / S3)]
    api -->|enqueue job id| redis[(Redis<br/>queue + rate limits)]
    redis --> worker[Worker<br/>RQ]
    worker --> s3
    worker --> db
    worker --> asr[Speech engine<br/>faster-whisper]
    worker --> llm[LLM<br/>OpenAI-compatible]
    api --> llm
    prom[Prometheus] -.scrapes.-> api
    prom -.scrapes.-> worker
    graf[Grafana] -.-> prom
```

| Component | Responsibility | Code |
|---|---|---|
| Frontend | Upload, progress, transcript player, summary, questions | `frontend/src` |
| API | Auth, validation, jobs, Q&A, exports, health, metrics | `backend/app/api`, `app/main.py` |
| Worker | Runs the pipeline for each job | `backend/app/worker` |
| Speech engine | Audio → timed segments | `backend/app/asr` |
| Text | Arabic normalization, WER/CER, chunking | `backend/app/text` |
| Q&A | BM25 retrieval + grounded answers with time citations | `backend/app/qa` |
| Summary | Map-reduce summary, extractive fallback | `backend/app/summary` |
| Storage / queue / limits | Infrastructure adapters | `backend/app/services` |

## A job's journey

```mermaid
sequenceDiagram
    participant U as User
    participant A as API
    participant S as Storage
    participant D as Database
    participant Q as Redis queue
    participant W as Worker

    U->>A: POST /api/v1/jobs (audio file)
    A->>A: check auth, rate limit, type, size
    A->>S: save file as <user>/<job>.<ext>
    A->>D: insert job (status=queued)
    A->>Q: enqueue job id
    A-->>U: 202 Accepted + job id
    loop every 2-3 s
        U->>A: GET /api/v1/jobs/{id}
        A-->>U: status, stage, progress
    end
    Q->>W: job id
    W->>D: status=processing
    W->>S: download audio
    W->>W: transcribe (progress → DB)
    W->>D: segments
    W->>D: chunks (for search)
    W->>W: summarize
    W->>D: summary, status=completed
    U->>A: POST /api/v1/jobs/{id}/ask
    A->>A: BM25 → top chunks → LLM
    A-->>U: answer + sources with start/end times
```

## Job states

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> processing: worker picks it up
    processing --> completed: transcribing → indexing → summarizing
    processing --> failed: any stage raises
    failed --> queued: POST /retry
    completed --> [*]
```

A failure in one stage keeps the results of earlier stages: a transcript is
saved before summarizing starts.

## Data model

```mermaid
erDiagram
    users ||--o{ jobs : owns
    users ||--o{ api_keys : owns
    jobs ||--o{ segments : has
    jobs ||--o{ chunks : has
    jobs ||--o{ questions : has
    users { uuid id string email string password_hash }
    api_keys { uuid id string key_hash string prefix datetime revoked_at }
    jobs { uuid id string status string stage float progress string storage_key text transcript_text text summary }
    segments { int index float start float end text text }
    chunks { int index float start float end text text text normalized_text }
    questions { uuid id text question text answer json sources string answered_by }
```

## Non-functional requirements and how they are met

| Requirement | How |
|---|---|
| Responsiveness | Uploads return 202 at once; heavy work in the worker |
| Reliability | Queue survives restarts; retries; idempotent jobs; stage results kept on failure |
| Scalability | Stateless API and worker pods; HPA on API CPU; workers scale by replicas |
| Security | Hashed passwords and API keys, JWT expiry, per-user isolation (404), rate limits, upload size/type checks, generated storage keys, non-root containers |
| Observability | JSON logs with request ids, Prometheus metrics (latency, jobs, real-time factor), Grafana dashboard, `/health` and `/ready` |
| Maintainability | Modules behind interfaces, tests (90% coverage), lint/format in CI, migrations, ADRs |
| Measurable quality | SADA WER/CER per dialect; Q&A golden set checked in CI |
