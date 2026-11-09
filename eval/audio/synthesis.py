"""Timbre TTS synthesis with caching."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from eval.config import EvalConfig, Language, VoiceName
from eval.stubs.backend_stubs import TTSResult, tts as stub_tts


@dataclass(frozen=True)
class SynthesisKey:
    """Cache key for TTS synthesis."""
    text: str
    language: Language
    voice: VoiceName
    model: str = "timbre-v3.0"

    def hash(self) -> str:
        """SHA256 of key components."""
        data = f"{self.text}|{self.language}|{self.voice}|{self.model}"
        return hashlib.sha256(data.encode()).hexdigest()[:32]


class SynthesisCache:
    """File-based cache for synthesized audio."""

    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.cache_dir / "index.json"
        self._index: dict[str, dict[str, Any]] = self._load_index()

    def _load_index(self) -> dict[str, dict[str, Any]]:
        if self.index_path.exists():
            with open(self.index_path, encoding="utf-8") as f:
                return json.load(f)
        return {}

    def _save_index(self) -> None:
        with open(self.index_path, "w", encoding="utf-8") as f:
            json.dump(self._index, f)

    def get(self, key: SynthesisKey) -> bytes | None:
        """Get cached audio bytes."""
        h = key.hash()
        entry = self._index.get(h)
        if not entry:
            return None
        path = self.cache_dir / entry["filename"]
        if path.exists():
            return path.read_bytes()
        return None

    def set(self, key: SynthesisKey, audio_bytes: bytes) -> None:
        """Cache audio bytes."""
        h = key.hash()
        filename = f"{h}.wav"
        path = self.cache_dir / filename
        path.write_bytes(audio_bytes)
        self._index[h] = {
            "filename": filename,
            "text": key.text,
            "language": key.language,
            "voice": key.voice,
            "model": key.model,
            "size": len(audio_bytes),
        }
        self._save_index()


class Synthesizer:
    """Timbre TTS synthesizer with caching and multi-voice support."""

    def __init__(self, config: EvalConfig, mock: bool = True):
        self.config = config
        self.mock = mock
        self.cache = SynthesisCache(config.audio_cache_dir)

    async def synthesize(self, text: str, language: Language, voice: VoiceName | None = None) -> TTSResult:
        """Synthesize text to speech.

        Args:
            text: Text to synthesize
            language: Target language
            voice: Override voice (default from config)

        Returns:
            TTSResult with audio bytes and metadata
        """
        voice = voice or self.config.TIMBRE_VOICE[language]
        key = SynthesisKey(text=text, language=language, voice=voice)

        # Check cache first
        cached = self.cache.get(key)
        if cached:
            # Estimate duration from cached audio
            import wave
            import io
            with wave.open(io.BytesIO(cached), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                duration = frames / rate
            return TTSResult(
                audio_bytes=cached,
                duration_seconds=duration,
                chars=len(text)
            )

        if self.mock:
            # Use stub for mock mode
            result = await stub_tts(text, language, voice)
        else:
            # Real Gnani Timbre call would go here
            raise NotImplementedError("Live Gnani calls not implemented in eval track")

        # Cache the result
        self.cache.set(key, result.audio_bytes)
        return result

    async def synthesize_batch(
        self,
        items: list[tuple[str, Language, VoiceName | None]]
    ) -> list[TTSResult]:
        """Synthesize multiple items with rate limiting."""
        from eval.stubs.backend_stubs import get_tts_rate_limiter

        limiter = get_tts_rate_limiter()
        results = []

        for text, lang, voice in items:
            await limiter.acquire()
            result = await self.synthesize(text, lang, voice)
            results.append(result)

        return results


def estimate_tts_credits(text: str) -> float:
    """Estimate TTS credits for text."""
    from eval.config import TTS_COST_PER_1K_CHARS
    return (len(text) / 1000.0) * TTS_COST_PER_1K_CHARS