"""Audio package."""

from eval.audio.synthesis import Synthesizer, SynthesisCache, SynthesisKey, estimate_tts_credits
from eval.audio.degradation import apply_phone_band, get_audio_duration, validate_duration, DegradationError
from eval.audio.noise import (
    generate_noise,
    mix_at_snr,
    apply_noise_at_snr,
    parse_snr_level,
    measure_snr_db,
    NoiseType,
)
from eval.audio.cache import AudioCache, CacheEntry

__all__ = [
    "Synthesizer",
    "SynthesisCache",
    "SynthesisKey",
    "estimate_tts_credits",
    "apply_phone_band",
    "get_audio_duration",
    "validate_duration",
    "DegradationError",
    "generate_noise",
    "mix_at_snr",
    "apply_noise_at_snr",
    "parse_snr_level",
    "measure_snr_db",
    "NoiseType",
    "AudioCache",
    "CacheEntry",
]