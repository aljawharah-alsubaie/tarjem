"""Hand jobs to the background worker.

Why a queue? Transcribing an hour of audio can take many minutes. An HTTP
request should answer in milliseconds, so the API only records the job and
returns its id. The heavy work happens elsewhere, and the client polls the
job status.

- "rq" mode: the job id is pushed to Redis. A separate worker process
  (app.worker.main) pulls it and runs the pipeline. If the API restarts,
  queued jobs are not lost. Workers can be scaled independently.
- "inline" mode: the pipeline runs in a background thread of the API.
  Good enough for a laptop (RQ workers do not run natively on Windows).
"""

from __future__ import annotations

import logging
import threading
import uuid
from functools import lru_cache

from app.core.config import get_settings

logger = logging.getLogger(__name__)

QUEUE_NAME = "transcription"


@lru_cache
def get_redis():
    from redis import Redis

    return Redis.from_url(get_settings().redis_url)


def enqueue_job(job_id: uuid.UUID) -> None:
    settings = get_settings()
    if settings.queue_mode == "rq":
        from rq import Queue, Retry

        queue = Queue(QUEUE_NAME, connection=get_redis())
        queue.enqueue(
            "app.worker.tasks.process_job",
            str(job_id),
            job_id=f"job-{job_id}",
            job_timeout=settings.job_timeout_seconds,
            retry=Retry(max=2, interval=[30, 120]),
        )
        logger.info("job enqueued", extra={"job_id": str(job_id), "queue": QUEUE_NAME})
        return

    from app.worker.tasks import process_job

    thread = threading.Thread(target=process_job, args=(str(job_id),), daemon=True)
    thread.start()
    logger.info("job started inline", extra={"job_id": str(job_id)})


def queue_healthy() -> bool:
    if get_settings().queue_mode != "rq":
        return True
    try:
        return bool(get_redis().ping())
    except Exception:
        return False
