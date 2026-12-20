from collections import deque
from threading import Lock
from time import monotonic

from app.core.errors import Problem


class AttemptLimit:
    """Bound attempts at a local operation across the running process."""

    def __init__(self, maximum: int, message: str):
        self.maximum = maximum
        self.message = message
        self.attempts: deque[float] = deque()
        self.lock = Lock()

    def reserve_attempt(self) -> None:
        with self.lock:
            now = monotonic()
            while self.attempts and now - self.attempts[0] >= 60:
                self.attempts.popleft()
            if len(self.attempts) >= self.maximum:
                raise Problem(429, self.message)
            self.attempts.append(now)

    def reset(self) -> None:
        with self.lock:
            self.attempts.clear()
