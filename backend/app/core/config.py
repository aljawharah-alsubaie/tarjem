"""All configuration in one place, read from environment variables.

Rule: code never contains secrets or environment-specific values.
The same image runs on a laptop, in CI and in Kubernetes; only the
environment variables change (the "twelve-factor app" approach).
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- App ---
    app_name: str = "Tarjem API"
    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    log_json: bool = False
    # NoDecode: accept comma-separated values (a,b,c) as well as JSON lists.
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )

    # --- Security ---
    # Development default only; production refuses to start without a real value.
    secret_key: str = "change-me-in-production-please-32-chars-min"  # noqa: S105
    access_token_minutes: int = 60 * 12
    password_iterations: int = 600_000

    # --- Database ---
    database_url: str = "sqlite:///./data/tarjem.db"

    # --- Queue ---
    # "inline": run jobs in a background thread of the API process (simple, works on Windows)
    # "rq":     push jobs to Redis; a separate worker process runs them (production)
    queue_mode: Literal["inline", "rq"] = "inline"
    redis_url: str = "redis://localhost:6379/0"
    job_timeout_seconds: int = 60 * 60 * 2

    # --- Storage ---
    storage_backend: Literal["local", "s3"] = "local"
    local_storage_path: str = "./data/storage"
    s3_endpoint_url: str | None = None
    s3_bucket: str = "tarjem-audio"
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_region: str = "us-east-1"

    # --- Uploads ---
    max_upload_mb: int = 200
    allowed_extensions: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [".mp3", ".wav", ".m4a", ".ogg", ".flac", ".webm", ".mp4"]
    )

    # --- Rate limiting ---
    rate_limit_per_minute: int = 60
    uploads_per_hour: int = 20

    # --- Speech recognition ---
    asr_engine: Literal["whisper", "fake"] = "whisper"
    asr_model_size: str = "small"
    asr_device: str = "cpu"
    asr_compute_type: str = "int8"

    # --- Language model (any OpenAI-compatible API) ---
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 60.0

    # --- Question answering ---
    chunk_max_words: int = 120
    qa_top_k: int = 4

    # --- Metrics ---
    worker_metrics_port: int = 9101

    @field_validator("cors_origins", "allowed_extensions", mode="before")
    @classmethod
    def _split_csv(cls, value: object) -> object:
        if isinstance(value, str):
            if value.strip().startswith("["):
                return json.loads(value)
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_base_url and self.llm_api_key)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.environment == "production" and settings.secret_key.startswith("change-me"):
        raise RuntimeError("SECRET_KEY must be set in production")
    return settings
