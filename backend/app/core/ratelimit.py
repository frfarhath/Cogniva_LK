# backend/app/core/ratelimit.py
"""Thread-safe sliding-window rate limiting."""

from collections import deque
from collections.abc import Callable
from math import ceil
from threading import Lock
from time import monotonic

from app.core.errors import RateLimitError


class SlidingWindowRateLimiter:
    """Limit requests per user over a rolling 60-second window."""

    def __init__(self) -> None:
        self._requests: dict[str, deque[float]] = {}
        self._lock = Lock()

    def check(self, user_id: str, limit: int) -> None:
        """Record an allowed request or raise 429 when its budget is exhausted."""
        if limit <= 0:
            return

        now = monotonic()

        with self._lock:
            requests = self._requests.setdefault(user_id, deque())

            while requests and now - requests[0] >= 60:
                requests.popleft()

            if len(requests) >= limit:
                retry_after = max(1, ceil(60 - (now - requests[0])))
                raise RateLimitError(headers={"Retry-After": str(retry_after)})

            requests.append(now)


class SlidingWindowLimiter:
    """Sliding-window limiter with an injectable clock for deterministic tests."""

    def __init__(self, clock: Callable[[], float] = monotonic) -> None:
        self._clock = clock
        self._requests: dict[str, deque[float]] = {}
        self._lock = Lock()

    def hit(
        self,
        key: str,
        limit: int,
        window_seconds: float = 60,
    ) -> float | None:
        """Record a request; return the remaining wait time if the limit is exceeded."""
        if limit <= 0:
            return None

        if window_seconds <= 0:
            raise ValueError("window_seconds must be greater than zero")

        now = self._clock()

        with self._lock:
            requests = self._requests.setdefault(key, deque())

            while requests and now - requests[0] >= window_seconds:
                requests.popleft()

            if len(requests) >= limit:
                return max(0.0, window_seconds - (now - requests[0]))

            requests.append(now)
            return None
