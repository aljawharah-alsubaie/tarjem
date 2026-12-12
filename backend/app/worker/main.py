"""Background worker process.

Run with:  python -m app.worker.main

It connects to Redis, waits for jobs on the "transcription" queue and runs
app.worker.tasks.process_job for each one. Run several workers to process
several recordings in parallel. The speech model is loaded once at start
(warm-up), not on the first job.
"""

from __future__ import annotations

import logging

from prometheus_client import start_http_server

from app.asr import get_engine
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.services.queue import QUEUE_NAME, get_redis

logger = logging.getLogger(__name__)


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)

    from rq import Queue, Worker

    start_http_server(settings.worker_metrics_port)
    logger.info("worker metrics on port %s", settings.worker_metrics_port)

    engine = get_engine()
    if hasattr(engine, "_load"):
        engine._load()  # warm-up: load the model before accepting jobs
    logger.info("speech engine ready: %s", engine.name)

    worker = Worker([Queue(QUEUE_NAME, connection=get_redis())], connection=get_redis())
    worker.work(with_scheduler=True)


if __name__ == "__main__":
    main()
