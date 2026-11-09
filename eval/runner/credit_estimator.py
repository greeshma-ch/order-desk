"""Credit estimation for eval runs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from eval.config import EvalConfig, Language, SNRLevel, VoiceName, STT_COST_PER_MINUTE, TTS_COST_PER_1K_CHARS


@dataclass(frozen=True)
class StageEstimate:
    """Credit estimate for a single stage."""
    name: str
    tts_chars: int
    stt_seconds: float
    tts_credits: float
    stt_credits: float
    total_credits: float


@dataclass(frozen=True)
class FullEstimate:
    """Complete credit estimate for eval run."""
    stages: tuple[StageEstimate, ...]
    total_tts_chars: int
    total_stt_seconds: float
    total_credits: float
    per_language: dict[Language, float]


def estimate_tts_chars_for_order(text: str) -> int:
    """Estimate TTS chars for an order (order text + ~4 reply messages)."""
    # Order text + ~4 agent replies of ~80 chars each
    return len(text) + 4 * 80


def estimate_stt_seconds_for_order() -> float:
    """Estimate STT seconds per order (customer note + ~3 owner commands)."""
    # Customer voice note ~8s + 3 owner commands ~6s each
    return 8.0 + 3 * 6.0


def estimate_stage1_credits(config: EvalConfig) -> StageEstimate:
    """Stage 1: Synthesize all items once (clean, no degradation)."""
    total_tts_chars = 0
    total_stt_seconds = 0.0

    for lang in config.languages:
        # Orders
        orders_per_lang = config.orders_per_lang_per_config * len(config.voices.get(lang, ("Kaveri",)))
        # Rough estimate: ~100 chars per order text
        total_tts_chars += orders_per_lang * 100
        # STT for each order at each SNR (but stage 1 is just synthesis)
        # Actually stage 1 = synthesize clean versions only

    tts_credits = (total_tts_chars / 1000.0) * TTS_COST_PER_1K_CHARS
    return StageEstimate(
        name="stage1_synthesize",
        tts_chars=total_tts_chars,
        stt_seconds=0.0,
        tts_credits=tts_credits,
        stt_credits=0.0,
        total_credits=tts_credits
    )


def estimate_stage2_credits(config: EvalConfig) -> StageEstimate:
    """Stage 2: Degrade locally (free) - no credits."""
    return StageEstimate(
        name="stage2_degrade",
        tts_chars=0,
        stt_seconds=0.0,
        tts_credits=0.0,
        stt_credits=0.0,
        total_credits=0.0
    )


def estimate_stage3_credits(config: EvalConfig) -> StageEstimate:
    """Stage 3: Run STT on all degraded versions."""
    total_stt_seconds = 0.0

    # For each language, each voice, each SNR level, each order
    for lang in config.languages:
        voices = config.voices.get(lang, ("Kaveri",))
        n_voices = len(voices)
        n_snr = len(config.snr_levels)
        n_orders = config.orders_per_lang_per_config

        # Each order + owner commands at each SNR
        # STT on: order (8s) + ~3 owner commands (6s each) = 26s per config per SNR
        stt_per_config = 26.0
        total_stt_seconds += n_voices * n_snr * n_orders * stt_per_config

    stt_credits = (total_stt_seconds / 60.0) * STT_COST_PER_MINUTE
    return StageEstimate(
        name="stage3_stt",
        tts_chars=0,
        stt_seconds=total_stt_seconds,
        tts_credits=0.0,
        stt_credits=stt_credits,
        total_credits=stt_credits
    )


def estimate_full_run(config: EvalConfig) -> FullEstimate:
    """Estimate credits for full eval run."""
    stages = (
        estimate_stage1_credits(config),
        estimate_stage2_credits(config),
        estimate_stage3_credits(config),
    )

    total_tts = sum(s.tts_chars for s in stages)
    total_stt = sum(s.stt_seconds for s in stages)
    total = sum(s.total_credits for s in stages)

    # Per-language breakdown
    per_lang = {}
    for lang in config.languages:
        voices = config.voices.get(lang, ("Kaveri",))
        n_voices = len(voices)
        n_snr = len(config.snr_levels)
        n_orders = config.orders_per_lang_per_config

        # TTS: orders * voices * ~100 chars
        lang_tts = n_orders * n_voices * 100
        # STT: orders * voices * SNR * 26s
        lang_stt = n_orders * n_voices * n_snr * 26.0

        lang_credits = (lang_tts / 1000.0) * TTS_COST_PER_1K_CHARS + (lang_stt / 60.0) * STT_COST_PER_MINUTE
        per_lang[lang] = lang_credits

    return FullEstimate(
        stages=stages,
        total_tts_chars=total_tts,
        total_stt_seconds=total_stt,
        total_credits=total,
        per_language=per_lang
    )


def print_estimate(estimate: FullEstimate) -> None:
    """Print formatted credit estimate."""
    print("\n" + "=" * 60)
    print("EVAL CREDIT ESTIMATE")
    print("=" * 60)
    for stage in estimate.stages:
        print(f"  {stage.name}:")
        print(f"    TTS: {stage.tts_chars:,} chars -> {stage.tts_credits:.2f} credits")
        print(f"    STT: {stage.stt_seconds:,.0f} seconds -> {stage.stt_credits:.2f} credits")
        print(f"    Total: {stage.total_credits:.2f} credits")
    print("-" * 60)
    print(f"  TOTAL: {estimate.total_credits:.2f} credits")
    print(f"    TTS chars: {estimate.total_tts_chars:,}")
    print(f"    STT seconds: {estimate.total_stt_seconds:,.0f}")
    print("\n  Per language:")
    for lang, credits in estimate.per_language.items():
        print(f"    {lang}: {credits:.2f} credits")
    print("=" * 60 + "\n")


def check_budget(estimate: FullEstimate, max_credits: float) -> bool:
    """Check if estimate is within budget."""
    return estimate.total_credits <= max_credits