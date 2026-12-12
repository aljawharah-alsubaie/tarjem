"""Shared test fixtures.

Every test run uses:
- a fresh SQLite database in a temp folder,
- a temp folder for uploaded files,
- the fake speech engine (no model download),
- no language model (extractive answers),
- jobs processed synchronously, so tests do not wait for threads.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator

import pytest

_TMP = tempfile.mkdtemp(prefix="tarjem-tests-")
os.environ.update(
    {
        "ENVIRONMENT": "test",
        "DATABASE_URL": f"sqlite:///{_TMP}/test.db",
        "LOCAL_STORAGE_PATH": f"{_TMP}/storage",
        "ASR_ENGINE": "fake",
        "QUEUE_MODE": "inline",
        "PASSWORD_ITERATIONS": "1000",  # fast hashing in tests only
        "LLM_BASE_URL": "",
        "LLM_API_KEY": "",
        "RATE_LIMIT_PER_MINUTE": "1000",
    }
)

from fastapi.testclient import TestClient  # noqa: E402

import app.models  # noqa: E402,F401  (registers tables on Base.metadata)
from app.asr import get_engine  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_engine as get_db_engine  # noqa: E402
from app.db.session import get_sessionmaker  # noqa: E402
from app.llm.client import get_chat_model  # noqa: E402
from app.services.rate_limit import get_rate_limiter  # noqa: E402
from app.services.storage import get_storage  # noqa: E402


def _clear_caches() -> None:
    for cached in (
        get_settings,
        get_engine,
        get_db_engine,
        get_sessionmaker,
        get_chat_model,
        get_rate_limiter,
        get_storage,
    ):
        cached.cache_clear()


@pytest.fixture(autouse=True)
def fresh_database() -> Iterator[None]:
    _clear_caches()
    engine = get_db_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def client(monkeypatch) -> Iterator[TestClient]:
    from app.api.routes import jobs as jobs_routes
    from app.main import create_app
    from app.worker.tasks import process_job

    # Run the pipeline immediately instead of in a background thread.
    monkeypatch.setattr(jobs_routes, "enqueue_job", lambda job_id: process_job(str(job_id)))
    with TestClient(create_app()) as test_client:
        yield test_client


def register_and_login(client: TestClient, email: str = "jojo@example.com") -> dict[str, str]:
    password = "a-strong-password"
    response = client.post("/api/v1/auth/register", json={"email": email, "password": password})
    assert response.status_code == 201, response.text
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def auth_headers(client: TestClient) -> dict[str, str]:
    return register_and_login(client)


def upload(
    client: TestClient,
    headers: dict[str, str],
    name: str = "meeting.m4a",
    data: bytes = b"fake-audio-bytes",
):
    return client.post(
        "/api/v1/jobs",
        headers=headers,
        files={"file": (name, data, "audio/mp4")},
        data={"title": "اجتماع الفريق"},
    )
