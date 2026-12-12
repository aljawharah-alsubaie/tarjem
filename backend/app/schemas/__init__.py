"""Request and response shapes (the public contract of the API).

These are separate from the database models on purpose: the database can
change (new columns, renamed fields) without breaking API clients, and we
never leak internal fields such as password hashes or storage keys.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import JobStage, JobStatus


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Auth ----------
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in_minutes: int


class UserOut(ORMModel):
    id: uuid.UUID
    email: str
    created_at: datetime


class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class ApiKeyOut(ORMModel):
    id: uuid.UUID
    name: str
    prefix: str
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None


class ApiKeyCreated(ApiKeyOut):
    key: str = Field(description="Shown once. Store it safely; it cannot be retrieved again.")


# ---------- Jobs ----------
class SegmentOut(ORMModel):
    index: int
    start: float
    end: float
    text: str


class JobSummaryOut(ORMModel):
    id: uuid.UUID
    title: str
    original_filename: str
    status: JobStatus
    stage: JobStage
    progress: float
    duration_seconds: float | None
    created_at: datetime
    completed_at: datetime | None


class JobOut(JobSummaryOut):
    size_bytes: int
    language: str
    model_name: str | None
    processing_seconds: float | None
    error: str | None
    summary: str | None
    summary_points: list[str] | None


class TranscriptOut(BaseModel):
    job_id: uuid.UUID
    text: str
    segments: list[SegmentOut]


class JobList(BaseModel):
    items: list[JobSummaryOut]
    total: int
    limit: int
    offset: int


# ---------- Questions ----------
class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)


class SourceOut(BaseModel):
    start: float
    end: float
    text: str
    score: float


class AnswerOut(ORMModel):
    id: uuid.UUID
    question: str
    answer: str
    sources: list[SourceOut]
    answered_by: str
    created_at: datetime


class ErrorOut(BaseModel):
    detail: str
