from __future__ import annotations

import uuid
from pathlib import Path
from typing import Annotated, BinaryIO

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import PlainTextResponse, StreamingResponse
from sqlalchemy import func, select

from app.api.deps import AppSettings, DbSession, RateLimitedUser
from app.llm.client import get_chat_model
from app.models import Job, JobStatus, Question
from app.observability import metrics
from app.qa.answer import answer_question, format_time
from app.schemas import (
    AnswerOut,
    AskRequest,
    JobList,
    JobOut,
    SegmentOut,
    TranscriptOut,
)
from app.services.queue import enqueue_job
from app.services.rate_limit import get_rate_limiter
from app.services.storage import get_storage
from app.text.chunking import TimedText

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])

AUDIO_MEDIA_TYPES = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".flac": "audio/flac",
    ".webm": "audio/webm",
    ".mp4": "video/mp4",
}


class _SizeLimitedReader:
    """Wraps an upload stream and stops once it passes the size limit.

    Without this, a client could send a 50 GB file and fill the disk; we
    must not trust the Content-Length header either.
    """

    def __init__(self, stream: BinaryIO, limit: int) -> None:
        self.stream = stream
        self.limit = limit
        self.read_bytes = 0

    def read(self, size: int = -1) -> bytes:
        chunk = self.stream.read(size)
        self.read_bytes += len(chunk)
        if self.read_bytes > self.limit:
            raise HTTPException(
                status_code=413,
                detail=f"File is larger than {self.limit // (1024 * 1024)} MB",
            )
        return chunk


def _get_owned_job(db: DbSession, job_id: uuid.UUID, user_id: uuid.UUID) -> Job:
    job = db.get(Job, job_id)
    # 404 (not 403) for other users' jobs: do not reveal that the id exists.
    if job is None or job.owner_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


@router.post("", response_model=JobOut, status_code=status.HTTP_202_ACCEPTED)
def create_job(
    user: RateLimitedUser,
    db: DbSession,
    settings: AppSettings,
    file: Annotated[UploadFile, File(description="Audio or video file")],
    title: Annotated[str | None, Form(max_length=255)] = None,
    # "auto" lets the speech model detect Arabic or English by itself.
    language: Annotated[str, Form(pattern=r"^(auto|ar|en)$")] = "auto",
):
    limit = get_rate_limiter().hit(f"uploads:{user.id}", settings.uploads_per_hour, 3600)
    if not limit.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Upload limit reached for this hour",
            headers={"Retry-After": str(limit.reset_in_seconds)},
        )

    filename = Path(file.filename or "audio").name
    extension = Path(filename).suffix.lower()
    if extension not in settings.allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file type. Allowed: {', '.join(settings.allowed_extensions)}",
        )

    job_id = uuid.uuid4()
    storage_key = f"{user.id}/{job_id}{extension}"
    storage = get_storage()
    size = storage.save(storage_key, _SizeLimitedReader(file.file, settings.max_upload_bytes))
    if size == 0:
        storage.delete(storage_key)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File is empty")

    job = Job(
        id=job_id,
        owner_id=user.id,
        title=(title or Path(filename).stem)[:255],
        original_filename=filename[:255],
        content_type=file.content_type,
        size_bytes=size,
        storage_key=storage_key,
        language=language,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    metrics.JOBS_CREATED.inc()
    enqueue_job(job.id)
    return job


@router.get("", response_model=JobList)
def list_jobs(
    user: RateLimitedUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    status_filter: Annotated[JobStatus | None, Query(alias="status")] = None,
):
    query = select(Job).where(Job.owner_id == user.id)
    if status_filter:
        query = query.where(Job.status == status_filter)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(query.order_by(Job.created_at.desc()).limit(limit).offset(offset)).all()
    return JobList(items=items, total=total, limit=limit, offset=offset)


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: uuid.UUID, user: RateLimitedUser, db: DbSession):
    return _get_owned_job(db, job_id, user.id)


@router.get("/{job_id}/transcript", response_model=TranscriptOut)
def get_transcript(job_id: uuid.UUID, user: RateLimitedUser, db: DbSession):
    job = _get_owned_job(db, job_id, user.id)
    return TranscriptOut(
        job_id=job.id,
        text=job.transcript_text or "",
        segments=[SegmentOut.model_validate(s) for s in job.segments],
    )


def _srt_time(seconds: float) -> str:
    millis = int(round(seconds * 1000))
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    secs, millis = divmod(millis, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


@router.get("/{job_id}/export", response_class=PlainTextResponse)
def export_transcript(
    job_id: uuid.UUID,
    user: RateLimitedUser,
    db: DbSession,
    fmt: Annotated[str, Query(alias="format", pattern="^(txt|srt)$")] = "txt",
):
    job = _get_owned_job(db, job_id, user.id)
    if fmt == "srt":
        blocks = [
            f"{i}\n{_srt_time(s.start)} --> {_srt_time(s.end)}\n{s.text}\n"
            for i, s in enumerate(job.segments, start=1)
        ]
        body, media = "\n".join(blocks), "application/x-subrip"
    else:
        body = "\n".join(f"[{format_time(s.start)}] {s.text}" for s in job.segments)
        media = "text/plain"
    return PlainTextResponse(
        body,
        media_type=f"{media}; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{job.id}.{fmt}"'},
    )


@router.get("/{job_id}/audio")
def get_audio(job_id: uuid.UUID, user: RateLimitedUser, db: DbSession):
    job = _get_owned_job(db, job_id, user.id)
    extension = Path(job.storage_key).suffix.lower()
    stream = get_storage().open_stream(job.storage_key)

    def iterate():
        try:
            while chunk := stream.read(256 * 1024):
                yield chunk
        finally:
            stream.close()

    return StreamingResponse(
        iterate(),
        media_type=AUDIO_MEDIA_TYPES.get(extension, "application/octet-stream"),
        headers={"Content-Length": str(job.size_bytes)},
    )


@router.post("/{job_id}/retry", response_model=JobOut, status_code=status.HTTP_202_ACCEPTED)
def retry_job(job_id: uuid.UUID, user: RateLimitedUser, db: DbSession):
    job = _get_owned_job(db, job_id, user.id)
    if job.status != JobStatus.FAILED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Only failed jobs can be retried"
        )
    job.status = JobStatus.QUEUED
    job.error = None
    job.progress = 0.0
    db.commit()
    enqueue_job(job.id)
    return job


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: uuid.UUID, user: RateLimitedUser, db: DbSession):
    job = _get_owned_job(db, job_id, user.id)
    if job.status == JobStatus.PROCESSING:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Job is still processing")
    get_storage().delete(job.storage_key)
    db.delete(job)
    db.commit()


@router.post("/{job_id}/ask", response_model=AnswerOut)
def ask(
    job_id: uuid.UUID,
    payload: AskRequest,
    user: RateLimitedUser,
    db: DbSession,
    settings: AppSettings,
):
    job = _get_owned_job(db, job_id, user.id)
    if job.status != JobStatus.COMPLETED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Job is not completed yet")

    chunks = [TimedText(c.start, c.end, c.text) for c in job.chunks]
    segments = [TimedText(s.start, s.end, s.text) for s in job.segments]
    result = answer_question(
        payload.question, chunks, get_chat_model(), top_k=settings.qa_top_k, segments=segments
    )

    question = Question(
        job_id=job.id,
        question=payload.question,
        answer=result.answer,
        sources=[s.as_dict() for s in result.sources],
        answered_by=result.answered_by,
    )
    db.add(question)
    db.commit()
    db.refresh(question)
    metrics.QUESTIONS.labels(result.answered_by).inc()
    return question


@router.get("/{job_id}/questions", response_model=list[AnswerOut])
def list_questions(job_id: uuid.UUID, user: RateLimitedUser, db: DbSession):
    job = _get_owned_job(db, job_id, user.id)
    return job.questions
