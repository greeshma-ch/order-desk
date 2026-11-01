import random
import threading
import time
from typing import Callable

from backend.app.config import Settings, get_settings


class TokenBucket:
    """Thread-safe token bucket rate limiter for Gnani speech APIs.

    Ensures requests do not exceed the configured requests-per-minute (RPM).
    Under a burst, allows at most `capacity` requests before throttling.
    """

    def __init__(
        self,
        rpm: float,
        capacity: float | None = None,
        initial_tokens: float | None = None,
        time_func: Callable[[], float] = time.monotonic,
        sleep_func: Callable[[float], None] = time.sleep,
    ):
        self.rpm = float(rpm)
        self.capacity = float(capacity if capacity is not None else rpm)
        self.tokens = float(initial_tokens if initial_tokens is not None else self.capacity)
        self.time_func = time_func
        self.sleep_func = sleep_func
        self.last_updated = self.time_func()
        self._lock = threading.Lock()

    def _replenish(self, now: float) -> None:
        if now > self.last_updated:
            elapsed = now - self.last_updated
            refill = elapsed * (self.rpm / 60.0)
            self.tokens = min(self.capacity, self.tokens + refill)
            self.last_updated = now

    def acquire(
        self,
        tokens: float = 1.0,
        wait: bool = True,
        max_wait: float | None = None,
    ) -> bool:
        """Acquires tokens from the bucket.

        If wait=True and insufficient tokens are available, sleeps until enough tokens refill.
        Returns True if tokens acquired, False if not acquired within max_wait or if wait=False.
        """
        with self._lock:
            now = self.time_func()
            self._replenish(now)

            if self.tokens >= tokens:
                self.tokens -= tokens
                return True

            if not wait:
                return False

            needed = tokens - self.tokens
            rate_per_sec = self.rpm / 60.0
            wait_time = needed / rate_per_sec if rate_per_sec > 0 else 0.0

            if max_wait is not None and wait_time > max_wait:
                return False

            self.sleep_func(wait_time)
            # Advance timestamp and consume refilled tokens
            self.last_updated = now + wait_time
            self.tokens = 0.0
            return True

    def try_acquire(self, tokens: float = 1.0) -> bool:
        """Non-blocking check to acquire tokens. Returns True if immediately granted."""
        return self.acquire(tokens=tokens, wait=False)

    def reset(self, tokens: float | None = None) -> None:
        """Resets bucket tokens and timer."""
        with self._lock:
            self.tokens = float(tokens if tokens is not None else self.capacity)
            self.last_updated = self.time_func()


_stt_limiter: TokenBucket | None = None
_tts_limiter: TokenBucket | None = None
_limiter_lock = threading.Lock()


def get_stt_rate_limiter(settings: Settings | None = None) -> TokenBucket:
    global _stt_limiter
    if settings is None:
        settings = get_settings()
    with _limiter_lock:
        if _stt_limiter is None or _stt_limiter.rpm != settings.GNANI_RATE_LIMIT_STT_RPM:
            _stt_limiter = TokenBucket(rpm=settings.GNANI_RATE_LIMIT_STT_RPM)
        return _stt_limiter


def get_tts_rate_limiter(settings: Settings | None = None) -> TokenBucket:
    global _tts_limiter
    if settings is None:
        settings = get_settings()
    with _limiter_lock:
        if _tts_limiter is None or _tts_limiter.rpm != settings.GNANI_RATE_LIMIT_TTS_RPM:
            _tts_limiter = TokenBucket(rpm=settings.GNANI_RATE_LIMIT_TTS_RPM)
        return _tts_limiter


def reset_rate_limiters() -> None:
    global _stt_limiter, _tts_limiter
    with _limiter_lock:
        _stt_limiter = None
        _tts_limiter = None


def compute_backoff(attempt: int, base_delay: float = 0.5, retry_after: str | None = None) -> float:
    """Computes retry delay for HTTP 429 rate limits with exponential backoff and jitter."""
    if retry_after is not None:
        try:
            val = float(retry_after)
            if val > 0:
                return val
        except ValueError:
            pass
    jitter = random.uniform(0.01, 0.1)
    return (base_delay * (2**attempt)) + jitter
