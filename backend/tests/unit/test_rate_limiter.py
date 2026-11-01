from typing import List

import httpx
import pytest
import respx
from backend.app.config import Settings
from backend.app.gnani.exceptions import GnaniRateLimitError
from backend.app.gnani.rate_limiter import (
    TokenBucket,
    compute_backoff,
)
from backend.app.gnani.stt import stt
from backend.app.gnani.tts import tts
from sqlalchemy.orm import Session


@pytest.mark.unit
def test_token_bucket_burst_never_exceeds_rpm():
    """Under an instantaneous burst, the token bucket grants at most RPM tokens."""
    current_time = 1000.0

    def mock_time() -> float:
        return current_time

    rpm = 15.0
    bucket = TokenBucket(rpm=rpm, time_func=mock_time)

    # Fire 40 requests in a burst at t=1000
    results = [bucket.try_acquire() for _ in range(40)]

    granted = sum(results)
    rejected = 40 - granted

    assert granted == int(rpm)
    assert rejected == 40 - int(rpm)


@pytest.mark.unit
def test_token_bucket_replenishes_over_time():
    """Tokens replenish at rate = rpm / 60.0 tokens per second."""
    current_time = 0.0

    def mock_time() -> float:
        return current_time

    rpm = 12.0  # 0.2 tokens per second
    bucket = TokenBucket(rpm=rpm, time_func=mock_time)

    # Empty the bucket
    assert sum(bucket.try_acquire() for _ in range(12)) == 12
    assert bucket.try_acquire() is False

    # Advance 10 seconds -> 10 * 0.2 = 2 tokens refilled
    current_time = 10.0
    assert sum(bucket.try_acquire() for _ in range(5)) == 2
    assert bucket.try_acquire() is False

    # Advance 60 seconds -> 60 * 0.2 = 12 tokens refilled (capped at capacity 12)
    current_time = 70.0
    assert sum(bucket.try_acquire() for _ in range(20)) == 12


@pytest.mark.unit
def test_token_bucket_acquire_waits_when_empty():
    """Acquire with wait=True calculates sleep duration and calls sleep_func."""
    current_time = 100.0
    slept_durations: List[float] = []

    def mock_time() -> float:
        return current_time

    def mock_sleep(seconds: float) -> None:
        nonlocal current_time
        slept_durations.append(seconds)
        current_time += seconds

    rpm = 60.0  # 1 token/sec
    bucket = TokenBucket(rpm=rpm, capacity=1.0, time_func=mock_time, sleep_func=mock_sleep)

    # 1st acquire succeeds immediately
    assert bucket.acquire(tokens=1.0, wait=True) is True
    assert len(slept_durations) == 0

    # 2nd acquire must wait 1.0s
    assert bucket.acquire(tokens=1.0, wait=True) is True
    assert len(slept_durations) == 1
    assert pytest.approx(slept_durations[0], abs=0.01) == 1.0


@pytest.mark.unit
def test_compute_backoff_exponential_and_retry_after():
    # Attempt 0: ~0.5s + jitter
    delay0 = compute_backoff(attempt=0, base_delay=0.5)
    assert 0.5 <= delay0 <= 0.65

    # Attempt 1: ~1.0s + jitter
    delay1 = compute_backoff(attempt=1, base_delay=0.5)
    assert 1.0 <= delay1 <= 1.15

    # Respects Retry-After header
    delay_hdr = compute_backoff(attempt=0, base_delay=0.5, retry_after="5.5")
    assert delay_hdr == 5.5


@pytest.mark.unit
@respx.mock
def test_stt_retries_429_with_backoff_and_raises_typed_error(
    db_session: Session, test_settings: Settings, sample_wav_bytes: bytes
):
    """HTTP 429 is retried with backoff and then raises GnaniRateLimitError."""
    route = respx.post(f"{test_settings.GNANI_BASE_URL}/stt/v3").respond(
        429,
        text="Rate limit exceeded",
        headers={"Retry-After": "0.1"},
    )

    slept_delays: List[float] = []

    def mock_sleep(delay: float) -> None:
        slept_delays.append(delay)

    with pytest.raises(GnaniRateLimitError) as exc:
        stt(
            audio_bytes=sample_wav_bytes,
            db=db_session,
            settings=test_settings,
            _sleep_func=mock_sleep,
        )

    assert "rate limit exceeded (429)" in str(exc.value)
    # 1 initial + 2 retries = 3 calls
    assert route.call_count == 3
    assert len(slept_delays) == 2


@pytest.mark.unit
@respx.mock
def test_stt_retries_429_then_succeeds(
    db_session: Session, test_settings: Settings, sample_wav_bytes: bytes
):
    route = respx.post(f"{test_settings.GNANI_BASE_URL}/stt/v3")
    route.side_effect = [
        httpx.Response(429, text="Too Many Requests"),
        httpx.Response(200, json={"transcript": "chaar chai", "detected_language": "hi-IN"}),
    ]

    result = stt(
        audio_bytes=sample_wav_bytes,
        db=db_session,
        settings=test_settings,
        _sleep_func=lambda _: None,
    )

    assert result["text"] == "chaar chai"
    assert route.call_count == 2


@pytest.mark.unit
@respx.mock
def test_tts_retries_429_with_backoff_and_raises_typed_error(
    db_session: Session, test_settings: Settings
):
    """HTTP 429 is retried with backoff and then raises GnaniRateLimitError."""
    route = respx.post(f"{test_settings.GNANI_BASE_URL}/api/v1/tts/inference").respond(
        429,
        text="TTS RPM limit reached",
    )

    slept_delays: List[float] = []

    def mock_sleep(delay: float) -> None:
        slept_delays.append(delay)

    with pytest.raises(GnaniRateLimitError) as exc:
        tts(
            text="Testing TTS rate limit",
            db=db_session,
            settings=test_settings,
            _sleep_func=mock_sleep,
        )

    assert "rate limit exceeded (429)" in str(exc.value)
    assert route.call_count == 3
    assert len(slept_delays) == 2


@pytest.mark.unit
@respx.mock
def test_tts_retries_429_then_succeeds(
    db_session: Session, test_settings: Settings, sample_wav_bytes: bytes
):
    route = respx.post(f"{test_settings.GNANI_BASE_URL}/api/v1/tts/inference")
    route.side_effect = [
        httpx.Response(429, text="Too Many Requests"),
        httpx.Response(200, content=sample_wav_bytes, headers={"Content-Type": "audio/wav"}),
    ]

    audio = tts(
        text="Aapka order ready hai",
        db=db_session,
        settings=test_settings,
        _sleep_func=lambda _: None,
    )

    assert audio == sample_wav_bytes
    assert route.call_count == 2
