"""In-process token-bucket rate limiter.

Keyed by an arbitrary string (typically `ip` or `ip:scope`). Each key gets a bucket that
refills continuously. `allow()` returns False when the bucket is empty → the caller returns
HTTP 429. No external service required.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass


@dataclass
class _Bucket:
    tokens: float
    last: float


class RateLimiter:
    def __init__(self, rate_per_minute: int = 60, burst: int | None = None) -> None:
        self.capacity = float(burst if burst is not None else rate_per_minute)
        self.refill_per_sec = rate_per_minute / 60.0
        self._buckets: dict[str, _Bucket] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, cost: float = 1.0) -> bool:
        now = time.monotonic()
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = _Bucket(tokens=self.capacity, last=now)
                self._buckets[key] = bucket
            # refill
            elapsed = now - bucket.last
            bucket.tokens = min(self.capacity, bucket.tokens + elapsed * self.refill_per_sec)
            bucket.last = now
            if bucket.tokens >= cost:
                bucket.tokens -= cost
                return True
            return False

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._buckets.clear()
            else:
                self._buckets.pop(key, None)
