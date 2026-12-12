"""Application factory.

`create_app()` builds the FastAPI app: logging, middleware, routes.
A factory (instead of a global app built at import time) lets tests build
a fresh app with different settings.

Run locally:  uvicorn app.main:app --reload
"""

from __future__ import annotations

import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.responses import Response

from app.api.routes import auth, health, jobs
from app.core.config import get_settings
from app.core.logging import configure_logging, request_id_var
from app.observability import metrics

logger = logging.getLogger(__name__)

API_DESCRIPTION = """
**Tarjem (ترجِم)** turns Arabic or English audio into a timestamped transcript,
a summary, and answers to questions — each answer quotes the exact passage
and its time in the recording.

Authenticate with `Authorization: Bearer <token>` from `/api/v1/auth/login`,
or with `X-API-Key: trj_...` created at `/api/v1/auth/api-keys`.
"""


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)

    app = FastAPI(title=settings.app_name, version="1.0.0", description=API_DESCRIPTION)

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        """Give every request an id (for log correlation) and record metrics."""
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("unhandled error")
            response = JSONResponse({"detail": "Internal server error"}, status_code=500)
        finally:
            request_id_var.reset(token)

        # Use the route template (/jobs/{job_id}), not the raw path, to keep metric labels few.
        route = request.scope.get("route")
        route_label = getattr(route, "path", "unmatched")
        elapsed = time.perf_counter() - started
        metrics.HTTP_REQUESTS.labels(request.method, route_label, str(response.status_code)).inc()
        metrics.HTTP_LATENCY.labels(request.method, route_label).observe(elapsed)
        response.headers["X-Request-ID"] = request_id
        return response

    # CORS is added last so it wraps everything else: even an error response
    # (500) carries the CORS headers, and the browser shows the real error
    # instead of a misleading "cannot reach the server".
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-RateLimit-Remaining", "Retry-After"],
    )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(jobs.router)

    @app.get("/metrics", include_in_schema=False)
    def prometheus_metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()
