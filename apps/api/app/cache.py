"""A tiny bounded TTL cache.

Search runs against a small, slow-changing table, so a short in-process cache
absorbs repeated keystrokes without adding a dependency. Entries are keyed by
the normalized query and invalidated when the instrument universe changes.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from typing import Generic, TypeVar

K = TypeVar("K")
V = TypeVar("V")


class TTLCache(Generic[K, V]):
    def __init__(self, max_entries: int, ttl_seconds: float, clock: Callable[[], float] = time.monotonic) -> None:
        self._max_entries = max_entries
        self._ttl = ttl_seconds
        self._clock = clock
        self._data: OrderedDict[K, tuple[float, V]] = OrderedDict()
        self._lock = threading.Lock()

    def __len__(self) -> int:
        return len(self._data)

    def get(self, key: K) -> V | None:
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if expires_at <= self._clock():
                del self._data[key]
                return None
            self._data.move_to_end(key)
            return value

    def set(self, key: K, value: V) -> None:
        with self._lock:
            self._data[key] = (self._clock() + self._ttl, value)
            self._data.move_to_end(key)
            while len(self._data) > self._max_entries:
                self._data.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


class TokenBucket:
    """Per-key token bucket for request rate limiting."""

    def __init__(
        self,
        capacity: int,
        refill_per_second: float,
        clock: Callable[[], float] = time.monotonic,
        max_keys: int = 2048,
    ) -> None:
        self._capacity = float(capacity)
        self._rate = refill_per_second
        self._clock = clock
        self._max_keys = max_keys
        self._buckets: dict[str, tuple[float, float]] = {}
        self._lock = threading.Lock()

    def consume(self, key: str, tokens: float = 1.0) -> tuple[bool, float]:
        """Return (allowed, seconds_until_one_token_available)."""
        now = self._clock()
        with self._lock:
            level, last = self._buckets.get(key, (self._capacity, now))
            level = min(self._capacity, level + (now - last) * self._rate)
            if level >= tokens:
                self._buckets[key] = (level - tokens, now)
                return True, 0.0
            self._buckets[key] = (level, now)
            if len(self._buckets) > self._max_keys:
                self._evict(now)
            return False, (tokens - level) / self._rate

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

    def _evict(self, now: float) -> None:
        stale = [
            key
            for key, (level, last) in self._buckets.items()
            if now - last > self._ttl_for_eviction and level >= self._capacity
        ]
        for key in stale[: len(stale) // 2 + 1]:
            del self._buckets[key]

    _ttl_for_eviction = 120.0
