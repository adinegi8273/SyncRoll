"""Slows down password guessing.

Failures are kept in memory, so the count is per server process.
With several API servers this would move to a shared store.
"""

from collections import deque
from threading import Lock
from time import monotonic


class FailureLimiter:

    def __init__(
        self,
        max_failures: int,
        window_seconds: float,
        max_keys: int = 10_000
    ):
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._failures: dict[str, deque[float]] = {}
        self._lock = Lock()

    def _recent(self, key: str) -> deque[float]:

        times = self._failures.get(key, deque())
        oldest_allowed = monotonic() - self.window_seconds

        while times and times[0] < oldest_allowed:
            times.popleft()

        if not times:
            self._failures.pop(key, None)

        return times

    def is_blocked(self, key: str) -> bool:

        with self._lock:
            return len(self._recent(key)) >= self.max_failures

    def add_failure(self, key: str) -> None:

        with self._lock:

            times = self._recent(key)
            times.append(monotonic())
            self._failures[key] = times

            # Do not let made-up usernames fill the memory.
            while len(self._failures) > self.max_keys:
                self._failures.pop(next(iter(self._failures)))

    def reset(self, key: str) -> None:

        with self._lock:
            self._failures.pop(key, None)


login_limiter = FailureLimiter(max_failures=10, window_seconds=300)
