"""Evaluation configuration."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


Language = Literal["en", "hi", "bn", "hinglish", "benglish"]
SNRLevel = Literal["clean", "20", "10", "5"]
VoiceName = Literal["Kaveri", "Poorvi", "Kirra"]


# Fixed STT language hints per SPEC section 11 + user confirmation
STT_LANG_HINT: dict[Language, str] = {
    "en": "en-IN",
    "hi": "hi-IN",
    "bn": "bn-IN",
    "hinglish": "hi-IN",      # Hinglish uses hi-IN hint
    "benglish": "bn-IN",      # Benglish uses bn-IN hint
}

# Timbre voices per language per user confirmation
TIMBRE_VOICE: dict[Language, VoiceName] = {
    "en": "Kaveri",       # en-IN
    "hi": "Poorvi",       # hi-en (Hindi/Hinglish)
    "bn": "Kirra",        # bn-IN (Bengali/Benglish)
    "hinglish": "Poorvi", # hi-en
    "benglish": "Kirra",  # bn-IN
}

# Cost constants per SPEC section 17
STT_COST_PER_MINUTE = 0.45       # credits
TTS_COST_PER_1K_CHARS = 2.70     # credits

# Rate limits per SPEC section 17 (margin under 60 req/min)
STT_RATE_LIMIT = 50              # requests/minute
TTS_RATE_LIMIT = 50              # requests/minute


@dataclass(frozen=True)
class EvalConfig:
    """Complete evaluation run configuration."""

    # Languages to evaluate
    languages: tuple[Language, ...] = ("en", "hi", "bn", "hinglish", "benglish")

    # SNR levels to test
    snr_levels: tuple[SNRLevel, ...] = ("clean", "20", "10", "5")

    # Voices to use (can test multiple per language)
    voices: dict[Language, tuple[VoiceName, ...]] = field(default_factory=lambda: {
        "en": ("Kaveri",),
        "hi": ("Poorvi",),
        "bn": ("Kirra",),
        "hinglish": ("Poorvi",),
        "benglish": ("Kirra",),
    })

    # Generator settings
    orders_per_lang_per_config: int = 15
    owner_commands_per_lang_per_config: int = 15
    dev_split: float = 0.7
    test_split: float = 0.3
    random_seed: int = 42

    # Audio degradation
    phone_band_sample_rate: int = 8000
    phone_band_low_hz: int = 300
    phone_band_high_hz: int = 3400
    apply_mu_law: bool = False

    # Noise types for synthetic noise
    noise_types: tuple[str, ...] = ("white", "pink", "brown")

    # Credit budget (set by human before large runs)
    max_credits_per_run: float = 100.0

    # Input/output paths
    lexicon_dir: Path = Path("lexicon")
    results_dir: Path = Path("eval/results")
    schema_dir: Path = Path("eval/schema")
    audio_cache_dir: Path = Path("eval/audio_cache")

    # Mock mode (always True for tests/CI)
    mock_gnani: bool = True

    def __post_init__(self) -> None:
        # Validate splits sum to 1.0
        total = self.dev_split + self.test_split
        if abs(total - 1.0) > 1e-9:
            raise ValueError(f"dev_split + test_split must equal 1.0, got {total}")

        # Create output directories
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self.schema_dir.mkdir(parents=True, exist_ok=True)
        self.audio_cache_dir.mkdir(parents=True, exist_ok=True)


# Default config instance
DEFAULT_CONFIG = EvalConfig()