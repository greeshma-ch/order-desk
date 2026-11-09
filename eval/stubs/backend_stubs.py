"""Backend stubs for eval track.

Provides the same function signatures as backend/app/gnani and backend/app/engine
so eval can run independently. All live Gnani calls are mocked.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from typing import Literal


# === Gnani STT/TTS stubs ===

@dataclass(frozen=True)
class STTResult:
    """Result from STT call."""
    text: str
    detected_lang: str
    duration_seconds: float


@dataclass(frozen=True)
class TTSResult:
    """Result from TTS call."""
    audio_bytes: bytes
    duration_seconds: float
    chars: int


class GnaniError(Exception):
    """Base Gnani error."""
    pass


class GnaniAuthError(GnaniError):
    """Invalid API key."""
    pass


class GnaniTimeoutError(GnaniError):
    """Request timed out."""
    pass


class GnaniRateLimitError(GnaniError):
    """Rate limit exceeded (429)."""
    pass


class GnaniBudgetError(GnaniError):
    """Credit budget exceeded."""
    pass


async def stt(audio_bytes: bytes, lang_hint: str | None = None) -> STTResult:
    """Mock STT - returns the original transcript for testing.

    In mock mode, we assume the audio was synthesized from a known transcript
    and return that transcript. Real implementation calls Gnani Prisma.
    """
    # In mock mode, we can't actually decode audio.
    # Tests should inject expected transcripts via a test harness.
    raise NotImplementedError("Mock STT requires test harness injection")


async def tts(text: str, lang: str, voice: str | None = None) -> TTSResult:
    """Mock TTS - returns silent WAV of appropriate duration.

    Real implementation calls Gnani Timbre.
    """
    # Rough estimate: ~150 chars per second of speech
    est_duration = max(0.5, len(text) / 150.0)
    # Return minimal valid WAV header (44 bytes) + silence
    import struct
    sample_rate = 16000
    num_samples = int(est_duration * sample_rate)
    wav_header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF", 36 + num_samples * 2, b"WAVE", b"fmt ", 16,
        1, 1, sample_rate, sample_rate * 2, 2, 16, b"data", num_samples * 2
    )
    silence = b"\x00" * (num_samples * 2)
    return TTSResult(
        audio_bytes=wav_header + silence,
        duration_seconds=est_duration,
        chars=len(text)
    )


# Cost calculators per SPEC section 17
def calculate_stt_cost(seconds: float) -> float:
    """STT cost in credits: 0.45 per minute."""
    return (seconds / 60.0) * 0.45


def calculate_tts_cost(chars: int) -> float:
    """TTS cost in credits: 2.70 per 1000 characters."""
    return (chars / 1000.0) * 2.70


# Rate limiters (token bucket)
class TokenBucket:
    """Simple token bucket rate limiter."""

    def __init__(self, rate_per_minute: int):
        self.rate = rate_per_minute / 60.0  # tokens per second
        self.tokens = float(rate_per_minute)
        self.last_update = 0.0

    async def acquire(self, tokens: int = 1) -> None:
        import time
        import asyncio
        now = time.monotonic()
        if self.last_update > 0:
            elapsed = now - self.last_update
            self.tokens = min(self.rate * 60, self.tokens + elapsed * self.rate)
        self.last_update = now
        if self.tokens < tokens:
            wait = (tokens - self.tokens) / self.rate
            await asyncio.sleep(wait)
            self.tokens = 0
        else:
            self.tokens -= tokens


_stt_limiter: TokenBucket | None = None
_tts_limiter: TokenBucket | None = None


def get_stt_rate_limiter() -> TokenBucket:
    global _stt_limiter
    if _stt_limiter is None:
        _stt_limiter = TokenBucket(50)
    return _stt_limiter


def get_tts_rate_limiter() -> TokenBucket:
    global _tts_limiter
    if _tts_limiter is None:
        _tts_limiter = TokenBucket(50)
    return _tts_limiter


def reset_rate_limiters() -> None:
    global _stt_limiter, _tts_limiter
    _stt_limiter = None
    _tts_limiter = None


# === Parser stubs ===

@dataclass(frozen=True)
class OrderParseResult:
    """Parsed order fields."""
    item: str | None = None
    variant: str | None = None
    quantity: float | None = None
    weight_kg: float | None = None
    date: str | None = None
    time: str | None = None
    mode: Literal["pickup", "delivery"] | None = None
    address: str | None = None
    message: str | None = None
    modifiers: tuple[str, ...] = ()
    missing_slots: tuple[str, ...] = ()
    confidence: float = 0.0


@dataclass(frozen=True)
class OwnerCommandResult:
    """Parsed owner command."""
    intent: Literal[
        "ACCEPT", "REJECT", "UNAVAILABLE", "READY", "OUT_FOR_DELIVERY",
        "READY_AND_DISPATCH", "DELAY", "RELAY", "LIST", "SUMMARY"
    ] | None = None
    order_ref: str | None = None
    item: str | None = None
    ready_at: str | None = None
    ready_in_minutes: int | None = None
    eta_minutes: int | None = None
    rider_name: str | None = None
    minutes: int | None = None
    free_text: str | None = None
    list_filter: Literal["pending", "today"] | None = None
    confidence: float = 0.0
    ambiguity: str | None = None


def parse_order(text: str, lang: str, menu: Any) -> OrderParseResult:
    """Mock order parser - returns empty result.

    Real implementation uses lexicon/*.yaml and rapidfuzz matching.
    """
    raise NotImplementedError("Mock parser requires test harness injection")


def parse_owner_command(
    text: str,
    lang: str,
    active_orders: list[Any]
) -> OwnerCommandResult:
    """Mock owner command parser - returns empty result.

    Real implementation uses lexicon/owner_verbs.yaml grammar.
    """
    raise NotImplementedError("Mock parser requires test harness injection")


# === DB models (read-only for eval) ===

class GnaniUsage:
    """Eval-only stub for gnani_usage table."""
    pass


class AudioCache:
    """Eval-only stub for audio_cache table."""
    pass