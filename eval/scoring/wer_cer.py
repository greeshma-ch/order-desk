"""WER/CER scoring using jiwer."""

from __future__ import annotations

import jiwer
from typing import Literal


def score_wer_cer(reference: str, hypothesis: str) -> tuple[float, float]:
    """Compute WER and CER between reference and hypothesis.

    Args:
        reference: Ground truth text
        hypothesis: STT output text

    Returns:
        (wer, cer) as floats in [0, 1]
    """
    # Normalize for comparison
    transform = jiwer.Compose([
        jiwer.ToLowerCase(),
        jiwer.RemovePunctuation(),
        jiwer.RemoveMultipleSpaces(),
        jiwer.Strip(),
    ])

    ref_norm = transform(reference)
    hyp_norm = transform(hypothesis)

    # Word Error Rate
    wer_result = jiwer.wer(ref_norm, hyp_norm)

    # Character Error Rate
    cer_result = jiwer.cer(ref_norm, hyp_norm)

    return float(wer_result), float(cer_result)


def score_wer_cer_detailed(reference: str, hypothesis: str) -> dict[str, float]:
    """Compute detailed WER/CER with breakdown."""
    transform = jiwer.Compose([
        jiwer.ToLowerCase(),
        jiwer.RemovePunctuation(),
        jiwer.RemoveMultipleSpaces(),
        jiwer.Strip(),
    ])

    ref_norm = transform(reference)
    hyp_norm = transform(hypothesis)

    # Use process_words for detailed breakdown
    result = jiwer.process_words(ref_norm, hyp_norm)

    return {
        "wer": result.wer,
        "cer": jiwer.cer(ref_norm, hyp_norm),
        "hits": result.hits,
        "substitutions": result.substitutions,
        "deletions": result.deletions,
        "insertions": result.insertions,
    }