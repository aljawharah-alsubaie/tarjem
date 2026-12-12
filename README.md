# Tarjem · ترجِم

**Arabic and English speech → timestamped transcript → summary → answers you can verify.**

Upload a lecture, meeting or interview, in Arabic (Saudi dialects included) or
English. Tarjem transcribes it, writes a summary, and answers questions about
it. Every answer quotes the exact passage and its time, with a button that
plays just that part of the recording.

Built as a production-style system: API, background workers, queue, object
storage, migrations, tests, CI/CD, metrics, Docker and Kubernetes — and
quality measured on **SADA**, the Saudi audio dataset published by SDAIA.

---

## Features

- **Arabic and English**: recordings (or automatic detection), questions, answers and the whole interface, with a language switch
- **Transcription** with [faster-whisper](https://github.com/SYSTRAN/faster-whisper), live progress per job
- **Clickable transcript**: every sentence seeks the audio player
- **Summary** with key points (any OpenAI-compatible LLM, or an offline extractive fallback)
- **Ask the recording**: BM25 retrieval + grounded answers with `[n]` citations, the quoted passage and its time range
- **Play the proof**: one click plays exactly the clip behind an answer and stops at its end; answers can be read aloud
- **Exports**: plain text and SRT subtitles
- **Accounts**: JWT login for people, revocable hashed API keys for programs
- **Protection**: per-user isolation, rate limits, upload size/type checks
- **Observability**: JSON logs with request ids, Prometheus metrics, Grafana dashboard, liveness/readiness probes
- **Evaluation**: WER/CER per Saudi dialect on SADA; Q&A golden set enforced in CI

## Architecture

```mermaid
flowchart LR
    fe[Next.js] --> api[FastAPI]
    api --> db[(PostgreSQL)]
    api --> s3[(MinIO / S3)]
    api --> redis[(Redis)]
    redis --> worker[RQ worker]
    worker --> asr[faster-whisper]
    worker --> llm[LLM]
    worker --> db
    worker --> s3
```

Details, sequence diagram and data model: [docs/architecture.md](docs/architecture.md).
Why each choice was made: [docs/decisions](docs/decisions/README.md).

## Quick start

### Option A — local, no Docker (Windows, macOS, Linux)

```powershell
# Backend
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1            # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
pip install "av<15" --only-binary=:all:  # see docs/decisions/002-pin-pyav.md
pip install -r requirements-asr.txt
copy ..\.env.example .env               # macOS/Linux: cp ../.env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs

```powershell
# Frontend (second terminal)
cd frontend
npm install
npm run dev
```

App: http://localhost:3000

Tip: set `ASR_ENGINE=fake` in `backend/.env` to try the whole app instantly
without downloading a speech model.

### Option B — the full stack with Docker

```bash
docker compose up --build
docker compose --profile monitoring up --build   # + Prometheus and Grafana
```

| Service | URL |
|---|---|
| App | http://localhost:3000 |
| API docs | http://localhost:8000/docs |
| MinIO console | http://localhost:9001 |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3001 |

## Using the API from a script

```bash
# 1. Log in and create an API key (shown once)
TOKEN=$(curl -s -X POST localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"me@example.com","password":"my-password"}' | jq -r .access_token)
KEY=$(curl -s -X POST localhost:8000/api/v1/auth/api-keys \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"name":"laptop"}' | jq -r .key)

# 2. Upload
JOB=$(curl -s -X POST localhost:8000/api/v1/jobs -H "X-API-Key: $KEY" \
  -F file=@meeting.m4a -F title="Weekly meeting" | jq -r .id)

# 3. Poll, then ask
curl -s localhost:8000/api/v1/jobs/$JOB -H "X-API-Key: $KEY" | jq .status
curl -s -X POST localhost:8000/api/v1/jobs/$JOB/ask -H "X-API-Key: $KEY" \
  -H "Content-Type: application/json" -d '{"question":"متى موعد التسليم؟"}'
```

## Quality

```bash
cd backend
pytest --cov          # 87 tests, ~90% coverage, no model download needed
ruff check . && ruff format --check .
```

Speech recognition on SADA (run `evaluation/sada_eval_kaggle.ipynb` on a free Kaggle GPU):

| Model | WER raw | WER normalized | CER normalized | Real-time factor |
|---|---:|---:|---:|---:|
| small | _run the notebook_ | | | |
| medium | | | | |
| large-v3 | | | | |

Per-dialect tables are written to `evaluation/results/*/report.md`.
How to read them: [evaluation/README.md](evaluation/README.md).

## Deploying to Kubernetes

CI publishes images to GitHub Container Registry on every push to `main`.

```bash
cp deploy/k8s/secrets.env.example deploy/k8s/secrets.env   # fill in real values
kubectl apply -k deploy/k8s
```

Includes probes, resource requests/limits, an API autoscaler, a migration
init container, a long grace period for workers, and an ingress for
`tarjem.local`.

## Project structure

```
backend/        FastAPI app, worker, tests, Alembic migrations
  app/api/        routes and dependencies (auth, rate limits)
  app/asr/        speech engines (faster-whisper, fake)
  app/text/       Arabic normalization, WER/CER, chunking
  app/qa/         BM25 retrieval and grounded answers
  app/summary/    summaries
  app/services/   storage, queue, rate limiting
  app/worker/     processing pipeline
frontend/       Next.js (RTL Arabic UI)
evaluation/     SADA evaluation, Q&A golden set, Kaggle notebook
experiments/    first experiments that led to the design
deploy/         Kubernetes, Prometheus, Grafana
docs/           architecture and decision records
```

## Roadmap

- [ ] Publish SADA results per dialect for small / medium / large-v3
- [ ] Embedding search (pgvector) compared with BM25 on the golden set
- [ ] Speaker diarization ("who said what")
- [ ] Golden set of questions on real SADA episodes; human vs. machine transcript gap
- [ ] httpOnly cookie sessions for the web app

## Data and licences

SADA © SDAIA and the Saudi Broadcasting Authority, released under CC BY-NC-SA 4.0
(non-commercial). It is used here for evaluation only and is not included in
this repository.
