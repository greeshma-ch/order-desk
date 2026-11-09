"""Token bucket rate limiter with 429 backoff."""

from __future__ import annotations

import asyncio
import random
import time
from typing import Optional


class TokenBucket:
    """Token bucket rate limiter with async acquire."""

    def __init__(self, rate_per_minute: int, burst: int | None = None):
        self.rate_per_second = rate_per_minute / 60.0
        self.capacity = burst or rate_per_minute
        self.tokens = float(self.capacity)
        self.last_update = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self, tokens: int = 1) -> None:
        """Acquire tokens, waiting if necessary."""
        async with self._lock:
            while True:
                now = time.monotonic()
                elapsed = now - self.last_update
                self.tokens = min(self.capacity, self.tokens + elapsed * self.rate_per_second)
                self.last_update = now

                if self.tokens >= tokens:
                    self.tokens -= tokens
                    return

                # Wait for tokens to become available
                wait_time = (tokens - self.tokens) / self.rate_per_second
                await asyncio.sleep(wait_time)


class RateLimitedClient:
    """Wrapper that enforces rate limits and handles 429 retry with backoff."""

    def __init__(
        self,
        stt_limiter: TokenBucket,
        tts_limiter: TokenBucket,
        max_retries: int = 5,
        base_backoff: float = 1.0,
        max_backoff: float = 30.0,
        jitter: float = 0.25
    ):
        self.stt_limiter = stt_limiter
        self.tts_limiter = tts_limiter
        self.max_retries = max_retries
        self.base_backoff = base_backoff
        self.max_backoff = max_backoff
        self.jitter = jitter

    async def call_stt(self, func, *args, **kwargs):
        """Call STT function with rate limiting and 429 retry."""
        from eval.stubs.backend_stubs import GnaniRateLimitError

        await self.stt_limiter.acquire()

        for attempt in range(self.max_retries + 1):
            try:
                return await func(*args, **kwargs)
            except GnaniRateLimitError as e:
                if attempt >= self.max_retries:
                    raise
                await self._backoff(attempt)

    async def call_tts(self, func, *args, **kwargs):
        """Call TTS function with rate limiting and 429 retry."""
        from eval.stubs.backend_stubs import GnaniRateLimitError

        await self.tts_limiter.acquire()

        for attempt in range(self.max_retries + 1):
            try:
                return await func(*args, **kwargs)
            except GnaniRateLimitError as e:
                if attempt >= self.max_retries:
                    raise
                await self._backoff(attempt)

    async def _backoff(self, attempt: int) -> None:
        """Exponential backoff with jitter."""
        delay = min(self.base_backoff * (2 ** attempt), self.max_backoff)
        jitter_range = delay * self.jitter
        delay += random.uniform(-jitter_range, jitter_range)
        delay = max(0, delay)
        await asyncio.sleep(delay)


# Global limiters (shared with backend stubs)
def get_stt_limiter() -> TokenBucket:
    from eval.stubs.backend_stubs import get_stt_rate_limiter
    return get_stt_rate_limiter()


def get_tts_limiter() -> TokenBucket:
    from eval.stubs.backend_stubs import get_tts_rate_limiter
    return get_tts_rate_limiter()


def create_rate_limited_client() -> RateLimitedClient:
    """Create a rate-limited client with default settings."""
    return RateLimitedClient(
        stt_limiter=get_stt_limiter(),
        tts_limiter=get_tts_limiter(),
    )