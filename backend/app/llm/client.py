"""Minimal client for any OpenAI-compatible chat API.

Many providers speak the same HTTP format (OpenAI, Groq, Together, a local
Ollama server, vLLM, ...). Supporting that one format keeps us free to
switch provider by changing three environment variables:
LLM_BASE_URL, LLM_API_KEY, LLM_MODEL.

We call the API with plain httpx instead of a vendor SDK: fewer
dependencies, and every request is visible in one function.
"""

from __future__ import annotations

import logging
import time
from functools import lru_cache
from typing import Protocol

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    pass


class ChatModel(Protocol):
    name: str

    def complete(self, system: str, user: str, max_tokens: int = 800) -> str: ...


class OpenAICompatibleChat:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 60.0,
        max_retries: int = 3,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.name = model
        self.timeout = timeout
        self.max_retries = max_retries

    def complete(self, system: str, user: str, max_tokens: int = 800) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.1,
            "max_tokens": max_tokens,
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        last_error: Exception | None = None

        for attempt in range(1, self.max_retries + 1):
            try:
                response = httpx.post(
                    f"{self.base_url}/chat/completions",
                    json=payload,
                    headers=headers,
                    timeout=self.timeout,
                )
                # Retry only on errors that may go away: rate limits and server errors.
                if response.status_code == 429 or response.status_code >= 500:
                    raise LLMError(f"provider returned {response.status_code}")
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["message"]["content"].strip()
            except (httpx.TransportError, LLMError) as exc:
                last_error = exc
                wait = 2 ** (attempt - 1)
                logger.warning(
                    "llm call failed, retrying",
                    extra={"attempt": attempt, "wait_seconds": wait, "error": str(exc)},
                )
                time.sleep(wait)
            except (httpx.HTTPStatusError, KeyError, IndexError, ValueError) as exc:
                raise LLMError(f"llm request failed: {exc}") from exc

        raise LLMError(f"llm unavailable after {self.max_retries} attempts: {last_error}")


@lru_cache
def get_chat_model() -> ChatModel | None:
    """Return the configured model, or None when no LLM is configured."""
    settings = get_settings()
    if not settings.llm_enabled:
        return None
    return OpenAICompatibleChat(
        base_url=settings.llm_base_url or "",
        api_key=settings.llm_api_key or "",
        model=settings.llm_model,
        timeout=settings.llm_timeout_seconds,
    )
