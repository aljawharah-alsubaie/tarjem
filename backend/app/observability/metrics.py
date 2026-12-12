"""Prometheus metrics.

Prometheus scrapes /metrics every few seconds and stores numbers over time.
Grafana then draws them. Three kinds:
- Counter:   only goes up (requests served, jobs failed).
- Histogram: distribution of values (request latency, processing time).
- Gauge:     goes up and down (jobs in progress).
"""

from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

HTTP_REQUESTS = Counter(
    "tarjem_http_requests_total",
    "HTTP requests handled by the API",
    ["method", "route", "status"],
)
HTTP_LATENCY = Histogram(
    "tarjem_http_request_seconds",
    "HTTP request latency",
    ["method", "route"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
JOBS_CREATED = Counter("tarjem_jobs_created_total", "Jobs created")
JOBS_FINISHED = Counter("tarjem_jobs_finished_total", "Jobs finished", ["status"])
JOBS_IN_PROGRESS = Gauge("tarjem_jobs_in_progress", "Jobs currently processing")
JOB_STAGE_SECONDS = Histogram(
    "tarjem_job_stage_seconds",
    "Time spent per pipeline stage",
    ["stage"],
    buckets=(1, 5, 15, 30, 60, 120, 300, 600, 1800, 3600),
)
ASR_REAL_TIME_FACTOR = Histogram(
    "tarjem_asr_real_time_factor",
    "Processing seconds per second of audio (lower is faster)",
    buckets=(0.05, 0.1, 0.25, 0.5, 0.75, 1, 1.5, 2, 4),
)
AUDIO_SECONDS = Counter("tarjem_audio_seconds_total", "Seconds of audio transcribed")
QUESTIONS = Counter("tarjem_questions_total", "Questions answered", ["answered_by"])
