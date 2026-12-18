from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.errors import AppError

# Process-local sliding-window limiter. Good enough for a single Render instance;
# swap for Redis/Upstash if the API is ever scaled horizontally.


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        bucket = self._hits[key]
        while bucket and bucket[0] <= now - window_seconds:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = max(1, int(window_seconds - (now - bucket[0])))
            raise AppError(
                "RATE_LIMITED",
                f"Too many requests. Try again in {retry_after}s.",
                429,
                retryable=True,
            )
        bucket.append(now)

    def reset(self) -> None:
        self._hits.clear()


limiter = RateLimiter()


def client_key(request: Request, scope: str) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    host = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
    return f"{scope}:{host}"
