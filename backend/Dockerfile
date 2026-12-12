# One image for both the API and the worker; the command decides which runs.
#
# Multi-stage build:
#   1. "builder" installs packages into a virtual environment.
#   2. "runtime" copies only that environment + our code. No compilers,
#      no pip cache: a smaller image with fewer things that can be attacked.

FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt requirements-asr.txt ./
RUN pip install -r requirements.txt

# The speech engine is large. Build with --build-arg WITH_ASR=false for an API-only image.
ARG WITH_ASR=true
RUN if [ "$WITH_ASR" = "true" ]; then pip install -r requirements-asr.txt; fi


FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    HF_HOME=/models

# Run as a normal user, never as root.
RUN useradd --create-home --uid 10001 tarjem \
    && mkdir -p /app/data /models \
    && chown -R tarjem:tarjem /app /models

COPY --from=builder /opt/venv /opt/venv
WORKDIR /app
COPY --chown=tarjem:tarjem . .

USER tarjem
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

# Default: the API. The worker overrides this with: python -m app.worker.main
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2 --proxy-headers"]
