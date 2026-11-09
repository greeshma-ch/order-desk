"""Shared types for eval - breaks circular imports."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from eval.config import Language, SNRLevel, VoiceName


@dataclass
class EvalItem:
    """Single evaluation item (order or owner command)."""
    id: str
    type: Literal["order", "owner_command"]
    language: Language
    config_name: str
    voice: VoiceName
    clean_text: str
    filled_slots: dict[str, str]
    intent: str | None = None  # For owner commands
    error: str | None = None


@dataclass
class EvalResult:
    """Result for a single eval item at a specific SNR."""
    item_id: str
    language: Language
    config_name: str
    voice: VoiceName
    snr: SNRLevel
    item_type: str

    # Audio
    clean_audio_bytes: bytes
    degraded_audio_bytes: bytes
    duration_seconds: float

    # STT
    stt_text: str
    stt_detected_lang: str
    stt_duration: float

    # Ground truth (for failure reporting)
    clean_text: str

    # Parsing (None = not evaluated; empty dict/str = evaluated with no result)
    parsed_fields: dict[str, Any] | None = None
    parsed_intent: str | None = None

    # Scores (None = not evaluated)
    wer: float | None = None
    cer: float | None = None
    field_accuracy: dict[str, bool] | None = None
    intent_accuracy: bool | None = None
    entity_accuracy: dict[str, bool] | None = None
    exact_match: bool | None = None

    # Parser evaluation status
    parser_evaluated: bool = False

    # Errors
    error: str | None = None