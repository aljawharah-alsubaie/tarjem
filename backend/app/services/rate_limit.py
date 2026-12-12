"""Fixed-window rate limiting.

Each user gets N requests per window (e.g. 60 per minute). We count
requests under a key like "rl:<user>:<bucket>:<window-number>". When the
count passes the limit, the API answers 429 Too Many Requests.

Redis is used when available so the limit is shared by every API replica.
Without Redis (local development) an in-memory counter is used.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from functools import lru_cache

from app.core.config import get_settings


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    remaining: int
    reset_in_seconds: int


class InMemoryRateLimiter:
    def __init__(self) -> None:
        self._counts: dict[str, int] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
        now = int(time.time())
        window = now // window_seconds
        bucket_key = f"{key}:{window}"
        with self._lock:
            # Drop counters from old windows so memory does not grow forever.
            for old in [k for k in self._counts if not k.endswith(f":{window}")]:
                del self._counts[old]
            count = self._counts.get(bucket_key, 0) + 1
            self._counts[bucket_key] = count
        reset = window_seconds - (now % window_seconds)
        return RateLimitResult(count <= limit, max(limit - count, 0), reset)


class RedisRateLimiter:
    def __init__(self, redis) -> None:
        self.redis = redis

    def hit(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
        now = int(time.time())
        window = now // window_seconds
        bucket_key = f"rl:{key}:{window}"
        pipe = self.redis.pipeline()
        pipe.incr(bucket_key)
        pipe.expire(bucket_key, window_seconds)
        count, _ = pipe.execute()
        reset = window_seconds - (now % window_seconds)
        return RateLimitResult(count <= limit, max(limit - count, 0), reset)


@lru_cache
def get_rate_limiter():
    if get_settings().queue_mode == "rq":
        from app.services.queue import get_redis

        return RedisRateLimiter(get_redis())
    return InMemoryRateLimiter()
