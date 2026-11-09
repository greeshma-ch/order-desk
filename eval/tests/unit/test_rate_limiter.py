"""Unit tests for rate limiter."""

from __future__ import annotations

import asyncio
import pytest
import time

from eval.runner.rate_limiter import TokenBucket, RateLimitedClient
from eval.stubs.backend_stubs import GnaniRateLimitError


pytestmark = pytest.mark.unit


class TestTokenBucket:
    """Tests for token bucket rate limiter."""

    @pytest.mark.asyncio
    async def test_acquire_immediate(self):
        """Acquire should succeed immediately when tokens available."""
        bucket = TokenBucket(rate_per_minute=60)  # 1 token/sec
        await bucket.acquire(1)
        assert bucket.tokens == 59.0

    @pytest.mark.asyncio
    async def test_acquire_waits(self):
        """Acquire should wait when tokens exhausted."""
        bucket = TokenBucket(rate_per_minute=60, burst=2)
        await bucket.acquire(2)  # Use all tokens
        assert bucket.tokens == 0.0

        start = time.monotonic()
        await bucket.acquire(1)
        elapsed = time.monotonic() - start
        # Should wait ~1 second for 1 token at 1/sec rate
        assert elapsed >= 0.9

    @pytest.mark.asyncio
    async def test_refill_over_time(self):
        """Tokens should refill over time."""
        bucket = TokenBucket(rate_per_minute=60, burst=1)
        await bucket.acquire(1)
        assert bucket.tokens == 0.0

        await asyncio.sleep(1.1)
        await bucket.acquire(1)  # Should not wait
        assert bucket.tokens >= 0.0


class TestRateLimitedClient:
    """Tests for RateLimitedClient with 429 retry."""

    @pytest.mark.asyncio
    async def test_success_no_retry(self):
        """Successful call should not retry."""
        client = RateLimitedClient(
            stt_limiter=TokenBucket(60),
            tts_limiter=TokenBucket(60),
            max_retries=3
        )

        call_count = 0

        async def success_func():
            nonlocal call_count
            call_count += 1
            return "ok"

        result = await client.call_stt(success_func)
        assert result == "ok"
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_429_retries_then_succeeds(self):
        """Should retry on 429 and succeed."""
        client = RateLimitedClient(
            stt_limiter=TokenBucket(60),
            tts_limiter=TokenBucket(60),
            max_retries=3,
            base_backoff=0.01,  # Fast for testing
            max_backoff=0.1
        )

        call_count = 0

        async def fail_twice_then_succeed():
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                raise GnaniRateLimitError("Rate limited")
            return "ok"

        result = await client.call_stt(fail_twice_then_succeed)
        assert result == "ok"
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_429_max_retries_exceeded(self):
        """Should raise after max retries."""
        client = RateLimitedClient(
            stt_limiter=TokenBucket(60),
            tts_limiter=TokenBucket(60),
            max_retries=2,
            base_backoff=0.01,
            max_backoff=0.1
        )

        async def always_fail():
            raise GnaniRateLimitError("Rate limited")

        with pytest.raises(GnaniRateLimitError):
            await client.call_stt(always_fail)

    @pytest.mark.asyncio
    async def test_rate_limit_enforced(self):
        """Rate limiter should enforce rate across calls."""
        client = RateLimitedClient(
            stt_limiter=TokenBucket(60, burst=5),  # 5 burst, then 1/sec
            tts_limiter=TokenBucket(60),
            max_retries=0
        )

        async def dummy():
            return "ok"

        # First 5 should be instant
        start = time.monotonic()
        for _ in range(5):
            await client.call_stt(dummy)
        elapsed = time.monotonic() - start
        assert elapsed < 0.5  # Should be nearly instant

        # 6th should wait ~1 second
        start = time.monotonic()
        await client.call_stt(dummy)
        elapsed = time.monotonic() - start
        assert elapsed >= 0.9


if __name__ == "__main__":
    pytest.main([__file__, "-v"])