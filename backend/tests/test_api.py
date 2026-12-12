import contextlib

from tests.conftest import register_and_login, upload


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_ready_reports_checks(client):
    body = client.get("/ready").json()
    assert body["status"] == "ready"
    assert body["checks"] == {"database": True, "storage": True, "queue": True}


def test_metrics_endpoint(client):
    client.get("/health")
    assert "tarjem_http_requests_total" in client.get("/metrics").text


def test_request_id_header(client):
    response = client.get("/health", headers={"X-Request-ID": "abc123"})
    assert response.headers["X-Request-ID"] == "abc123"


# ---------- auth ----------
def test_register_login_me(client):
    headers = register_and_login(client)
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["email"] == "jojo@example.com"


def test_duplicate_email_rejected(client):
    register_and_login(client)
    response = client.post(
        "/api/v1/auth/register", json={"email": "JOJO@example.com", "password": "another-password"}
    )
    assert response.status_code == 409


def test_wrong_password(client):
    register_and_login(client)
    response = client.post(
        "/api/v1/auth/login", json={"email": "jojo@example.com", "password": "wrong-password"}
    )
    assert response.status_code == 401


def test_short_password_rejected(client):
    response = client.post("/api/v1/auth/register", json={"email": "a@b.com", "password": "123"})
    assert response.status_code == 422


def test_requires_auth(client):
    assert client.get("/api/v1/jobs").status_code == 401
    assert (
        client.get("/api/v1/jobs", headers={"Authorization": "Bearer nonsense"}).status_code == 401
    )


def test_api_key_lifecycle(client, auth_headers):
    created = client.post("/api/v1/auth/api-keys", headers=auth_headers, json={"name": "script"})
    assert created.status_code == 201
    key = created.json()["key"]
    assert key.startswith("trj_")

    assert client.get("/api/v1/jobs", headers={"X-API-Key": key}).status_code == 200

    listed = client.get("/api/v1/auth/api-keys", headers=auth_headers).json()
    assert "key" not in listed[0]  # the secret is never shown again

    key_id = created.json()["id"]
    assert client.delete(f"/api/v1/auth/api-keys/{key_id}", headers=auth_headers).status_code == 204
    assert client.get("/api/v1/jobs", headers={"X-API-Key": key}).status_code == 401


def test_login_rate_limited(client):
    register_and_login(client)
    codes = [
        client.post(
            "/api/v1/auth/login", json={"email": "jojo@example.com", "password": "x"}
        ).status_code
        for _ in range(12)
    ]
    assert 429 in codes


# ---------- jobs ----------
def test_upload_and_process_job(client, auth_headers):
    response = upload(client, auth_headers)
    assert response.status_code == 202, response.text
    job_id = response.json()["id"]

    job = client.get(f"/api/v1/jobs/{job_id}", headers=auth_headers).json()
    assert job["status"] == "completed"
    assert job["stage"] == "done"
    assert job["progress"] == 1.0
    assert job["model_name"] == "fake"
    assert job["summary"]

    transcript = client.get(f"/api/v1/jobs/{job_id}/transcript", headers=auth_headers).json()
    assert len(transcript["segments"]) == 5
    assert transcript["segments"][0]["start"] == 0.0


def test_list_jobs(client, auth_headers):
    upload(client, auth_headers)
    upload(client, auth_headers)
    body = client.get("/api/v1/jobs?limit=1", headers=auth_headers).json()
    assert body["total"] == 2 and len(body["items"]) == 1
    completed = client.get("/api/v1/jobs?status=completed", headers=auth_headers).json()
    assert completed["total"] == 2


def test_rejects_unsupported_file(client, auth_headers):
    response = upload(client, auth_headers, name="virus.exe")
    assert response.status_code == 415


def test_rejects_empty_file(client, auth_headers):
    assert upload(client, auth_headers, data=b"").status_code == 400


def test_rejects_too_large_file(client, auth_headers, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    assert upload(client, auth_headers).status_code == 413


def test_filename_cannot_escape_storage(client, auth_headers):
    response = upload(client, auth_headers, name="../../evil.m4a")
    assert response.status_code == 202
    assert response.json()["original_filename"] == "evil.m4a"


def test_users_cannot_see_each_other(client, auth_headers):
    job_id = upload(client, auth_headers).json()["id"]
    other = register_and_login(client, email="other@example.com")
    assert client.get(f"/api/v1/jobs/{job_id}", headers=other).status_code == 404
    assert client.get("/api/v1/jobs", headers=other).json()["total"] == 0


def test_ask_question_with_sources(client, auth_headers):
    job_id = upload(client, auth_headers).json()["id"]
    response = client.post(
        f"/api/v1/jobs/{job_id}/ask", headers=auth_headers, json={"question": "متى موعد التسليم؟"}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["sources"]
    first = body["sources"][0]
    assert first["start"] <= 9.5 < first["end"] or "التسليم" in first["text"]

    history = client.get(f"/api/v1/jobs/{job_id}/questions", headers=auth_headers).json()
    assert len(history) == 1


def test_export_formats(client, auth_headers):
    job_id = upload(client, auth_headers).json()["id"]
    srt = client.get(f"/api/v1/jobs/{job_id}/export?format=srt", headers=auth_headers)
    assert srt.status_code == 200 and "00:00:00,000 --> 00:00:04,000" in srt.text
    txt = client.get(f"/api/v1/jobs/{job_id}/export?format=txt", headers=auth_headers)
    assert txt.text.startswith("[00:00]")


def test_audio_download(client, auth_headers):
    job_id = upload(client, auth_headers, data=b"0123456789").json()["id"]
    audio = client.get(f"/api/v1/jobs/{job_id}/audio", headers=auth_headers)
    assert audio.status_code == 200 and audio.content == b"0123456789"


def test_delete_job(client, auth_headers):
    job_id = upload(client, auth_headers).json()["id"]
    assert client.delete(f"/api/v1/jobs/{job_id}", headers=auth_headers).status_code == 204
    assert client.get(f"/api/v1/jobs/{job_id}", headers=auth_headers).status_code == 404


def test_failed_job_records_error_and_can_retry(client, auth_headers, monkeypatch):
    import app.worker.tasks as tasks

    class Broken:
        name = "broken"

        def transcribe(self, *args, **kwargs):
            raise RuntimeError("model crashed")

    monkeypatch.setattr(tasks, "get_engine", lambda: Broken())

    from app.api.routes import jobs as jobs_routes

    def run_quietly(job_id):
        with contextlib.suppress(RuntimeError):
            tasks.process_job(str(job_id))

    monkeypatch.setattr(jobs_routes, "enqueue_job", run_quietly)
    job_id = upload(client, auth_headers).json()["id"]
    job = client.get(f"/api/v1/jobs/{job_id}", headers=auth_headers).json()
    assert job["status"] == "failed" and "model crashed" in job["error"]

    monkeypatch.setattr(
        tasks,
        "get_engine",
        lambda: __import__("app.asr.fake_engine", fromlist=["FakeEngine"]).FakeEngine(),
    )
    retried = client.post(f"/api/v1/jobs/{job_id}/retry", headers=auth_headers)
    assert retried.status_code == 202
    assert (
        client.get(f"/api/v1/jobs/{job_id}", headers=auth_headers).json()["status"] == "completed"
    )


def test_ask_before_completion_conflicts(client, auth_headers, monkeypatch):
    from app.api.routes import jobs as jobs_routes

    monkeypatch.setattr(jobs_routes, "enqueue_job", lambda job_id: None)
    job_id = upload(client, auth_headers).json()["id"]
    response = client.post(
        f"/api/v1/jobs/{job_id}/ask", headers=auth_headers, json={"question": "سؤال"}
    )
    assert response.status_code == 409


def test_rate_limit_per_user(client, auth_headers, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "rate_limit_per_minute", 3)
    codes = [client.get("/api/v1/jobs", headers=auth_headers).status_code for _ in range(5)]
    assert codes[:3] == [200, 200, 200] and codes[-1] == 429


# ---------- languages ----------
def test_english_recording_end_to_end(client, auth_headers):
    response = client.post(
        "/api/v1/jobs",
        headers=auth_headers,
        files={"file": ("meeting.mp3", b"fake", "audio/mpeg")},
        data={"language": "en"},
    )
    assert response.status_code == 202, response.text
    job_id = response.json()["id"]
    job = client.get(f"/api/v1/jobs/{job_id}", headers=auth_headers).json()
    assert job["language"] == "en" and "meeting" in job["summary"].lower()

    answer = client.post(
        f"/api/v1/jobs/{job_id}/ask",
        headers=auth_headers,
        json={"question": "When is the deadline?"},
    ).json()
    assert answer["answer"].startswith("Closest passage")
    assert "deadline" in answer["sources"][0]["text"]


def test_auto_language_is_resolved(client, auth_headers):
    job_id = upload(client, auth_headers).json()["id"]  # no language: defaults to auto
    assert client.get(f"/api/v1/jobs/{job_id}", headers=auth_headers).json()["language"] == "ar"


def test_unsupported_language_rejected(client, auth_headers):
    response = client.post(
        "/api/v1/jobs",
        headers=auth_headers,
        files={"file": ("a.mp3", b"x", "audio/mpeg")},
        data={"language": "fr"},
    )
    assert response.status_code == 422


def test_server_errors_keep_cors_headers(client, auth_headers, monkeypatch):
    import app.api.deps as deps

    def broken_limiter():
        raise RuntimeError("redis is down")

    monkeypatch.setattr(deps, "get_rate_limiter", broken_limiter)
    response = client.get(
        "/api/v1/jobs", headers={**auth_headers, "Origin": "http://localhost:3000"}
    )
    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
