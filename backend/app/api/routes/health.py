"""Health endpoints, used by Docker, Kubernetes and load balancers.

/health  liveness:  "is the process alive?"  Cheap; never touches dependencies.
                    If it fails, the orchestrator restarts the container.
/ready   readiness: "can it serve traffic right now?" Checks DB, storage, queue.
                    If it fails, traffic is routed elsewhere but the pod is not killed.
"""

from __future__ import annotations

from fastapi import APIRouter, Response, status
from sqlalchemy import text

from app.db.session import get_engine
from app.services.queue import queue_healthy
from app.services.storage import get_storage

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "tarjem-api"}


@router.get("/ready")
def ready(response: Response) -> dict[str, object]:
    checks: dict[str, bool] = {}
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        checks["database"] = True
    except Exception:
        checks["database"] = False
    try:
        checks["storage"] = get_storage().healthy()
    except Exception:
        checks["storage"] = False
    checks["queue"] = queue_healthy()

    ok = all(checks.values())
    if not ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "ready" if ok else "not_ready", "checks": checks}
