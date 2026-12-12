"""The processing pipeline for one job.

    queued ──► transcribing ──► indexing ──► summarizing ──► completed
                    │                │              │
                    └────────────────┴──────────────┴──► failed

Each stage commits its result before the next starts, so the user sees
progress, and a failure in summarizing does not throw away a good
transcript.
"""

from __future__ import annotations

import logging
import time
import uuid

from sqlalchemy import delete

from app.asr import get_engine
from app.core.config import get_settings
from app.db.base import utcnow
from app.db.session import session_scope
from app.llm.client import get_chat_model
from app.models import Chunk, Job, JobStage, JobStatus, Segment
from app.observability import metrics
from app.services.storage import get_storage
from app.summary.summarizer import summarize
from app.text.arabic import normalize_arabic
from app.text.chunking import TimedText, build_chunks

logger = logging.getLogger(__name__)

PROGRESS_WEIGHTS = {
    JobStage.TRANSCRIBING: (0.0, 0.85),
    JobStage.INDEXING: (0.85, 0.9),
    JobStage.SUMMARIZING: (0.9, 1.0),
}


def _set_stage(job_id: uuid.UUID, stage: JobStage, progress: float | None = None) -> None:
    with session_scope() as session:
        job = session.get(Job, job_id)
        if job is None:
            return
        job.stage = stage
        if progress is not None:
            job.progress = round(progress, 3)


class _ProgressReporter:
    """Writes transcription progress to the DB, at most once every 2 seconds."""

    def __init__(self, job_id: uuid.UUID) -> None:
        self.job_id = job_id
        self.last_write = 0.0

    def __call__(self, fraction: float) -> None:
        now = time.monotonic()
        if now - self.last_write < 2.0 and fraction < 1.0:
            return
        self.last_write = now
        low, high = PROGRESS_WEIGHTS[JobStage.TRANSCRIBING]
        _set_stage(self.job_id, JobStage.TRANSCRIBING, low + (high - low) * fraction)


def _transcribe(job_id: uuid.UUID, storage_key: str, language: str) -> tuple[list[TimedText], str]:
    """Returns the segments and the language actually used (detected when "auto")."""
    started = time.perf_counter()
    _set_stage(job_id, JobStage.TRANSCRIBING, 0.0)
    engine = get_engine()
    with get_storage().open_local(storage_key) as audio_path:
        result = engine.transcribe(
            audio_path, language=language, on_progress=_ProgressReporter(job_id)
        )

    with session_scope() as session:
        job = session.get(Job, job_id)
        session.execute(delete(Segment).where(Segment.job_id == job_id))
        for index, segment in enumerate(result.segments):
            session.add(
                Segment(
                    job_id=job_id,
                    index=index,
                    start=segment.start,
                    end=segment.end,
                    text=segment.text.strip(),
                )
            )
        job.transcript_text = result.text
        job.duration_seconds = result.duration_seconds
        job.model_name = result.model_name
        job.language = result.language

    metrics.JOB_STAGE_SECONDS.labels("transcribing").observe(time.perf_counter() - started)
    metrics.AUDIO_SECONDS.inc(result.duration_seconds)
    if result.duration_seconds:
        metrics.ASR_REAL_TIME_FACTOR.observe(result.real_time_factor)
    logger.info(
        "transcription finished",
        extra={
            "job_id": str(job_id),
            "segments": len(result.segments),
            "audio_seconds": round(result.duration_seconds, 1),
            "real_time_factor": round(result.real_time_factor, 3),
        },
    )
    return result.segments, result.language


def _index(job_id: uuid.UUID, segments: list[TimedText]) -> None:
    started = time.perf_counter()
    low, _ = PROGRESS_WEIGHTS[JobStage.INDEXING]
    _set_stage(job_id, JobStage.INDEXING, low)
    chunks = build_chunks(segments, max_words=get_settings().chunk_max_words)
    with session_scope() as session:
        session.execute(delete(Chunk).where(Chunk.job_id == job_id))
        for index, chunk in enumerate(chunks):
            session.add(
                Chunk(
                    job_id=job_id,
                    index=index,
                    start=chunk.start,
                    end=chunk.end,
                    text=chunk.text,
                    normalized_text=normalize_arabic(chunk.text),
                )
            )
    metrics.JOB_STAGE_SECONDS.labels("indexing").observe(time.perf_counter() - started)


def _summarize(job_id: uuid.UUID, segments: list[TimedText], language: str) -> None:
    started = time.perf_counter()
    low, _ = PROGRESS_WEIGHTS[JobStage.SUMMARIZING]
    _set_stage(job_id, JobStage.SUMMARIZING, low)
    result = summarize(segments, get_chat_model(), language=language)
    with session_scope() as session:
        job = session.get(Job, job_id)
        job.summary = result.summary
        job.summary_points = result.points
    metrics.JOB_STAGE_SECONDS.labels("summarizing").observe(time.perf_counter() - started)


def process_job(job_id_str: str) -> None:
    """Entry point called by the worker (or by a thread in inline mode)."""
    job_id = uuid.UUID(job_id_str)

    with session_scope() as session:
        job = session.get(Job, job_id)
        if job is None:
            logger.warning("job not found", extra={"job_id": job_id_str})
            return
        if job.status == JobStatus.COMPLETED:
            # Idempotency: a retried or duplicated message must not redo finished work.
            logger.info("job already completed, skipping", extra={"job_id": job_id_str})
            return
        job.status = JobStatus.PROCESSING
        job.started_at = utcnow()
        job.error = None
        storage_key, language = job.storage_key, job.language

    metrics.JOBS_IN_PROGRESS.inc()
    try:
        segments, detected_language = _transcribe(job_id, storage_key, language)
        _index(job_id, segments)
        _summarize(job_id, segments, detected_language)
    except Exception as exc:
        logger.exception("job failed", extra={"job_id": job_id_str})
        with session_scope() as session:
            job = session.get(Job, job_id)
            if job is not None:
                job.status = JobStatus.FAILED
                job.error = f"{type(exc).__name__}: {exc}"[:2000]
        metrics.JOBS_FINISHED.labels("failed").inc()
        raise
    finally:
        metrics.JOBS_IN_PROGRESS.dec()

    with session_scope() as session:
        job = session.get(Job, job_id)
        job.status = JobStatus.COMPLETED
        job.stage = JobStage.DONE
        job.progress = 1.0
        job.completed_at = utcnow()
        if job.started_at:
            job.processing_seconds = (job.completed_at - job.started_at).total_seconds()
    metrics.JOBS_FINISHED.labels("completed").inc()
    logger.info("job completed", extra={"job_id": job_id_str})
