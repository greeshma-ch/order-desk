"""Phone-band degradation using ffmpeg."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from eval.config import EvalConfig


class DegradationError(Exception):
    """Audio degradation failed."""
    pass


def apply_phone_band(
    input_wav: bytes,
    config: EvalConfig,
    apply_mu_law: bool | None = None
) -> bytes:
    """Apply phone-band degradation to WAV audio.

    Args:
        input_wav: Input WAV bytes (16kHz mono expected)
        config: EvalConfig with phone band parameters
        apply_mu_law: Override mu-law setting

    Returns:
        Degraded WAV bytes at 8kHz

    Raises:
        DegradationError: If ffmpeg fails
    """
    mu_law = apply_mu_law if apply_mu_law is not None else config.apply_mu_law

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as inf:
        inf.write(input_wav)
        in_path = Path(inf.name)

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as outf:
        out_path = Path(outf.name)

    try:
        # Build ffmpeg filter chain
        filters = [
            f"aresample={config.phone_band_sample_rate}",
            f"highpass=f={config.phone_band_low_hz}",
            f"lowpass=f={config.phone_band_high_hz}",
        ]

        if mu_law:
            # Mu-law encoding then decoding to simulate codec artifacts
            filters.append("aformat=sample_fmts=mulaw")
            filters.append("aformat=sample_fmts=s16")

        filter_str = ",".join(filters)

        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(in_path),
            "-af", filter_str,
            "-ac", "1",  # Force mono
            "-ar", str(config.phone_band_sample_rate),
            str(out_path)
        ]

        result = subprocess.run(cmd, capture_output=True, timeout=30)
        if result.returncode != 0:
            raise DegradationError(f"ffmpeg failed: {result.stderr.decode()}")

        return out_path.read_bytes()

    finally:
        in_path.unlink(missing_ok=True)
        out_path.unlink(missing_ok=True)


def get_audio_duration(wav_bytes: bytes) -> float:
    """Get duration of WAV audio in seconds."""
    import wave
    import io

    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return frames / rate


def validate_duration(original: bytes, degraded: bytes, tolerance_ms: int = 50) -> bool:
    """Validate that degradation preserves duration within tolerance."""
    dur_orig = get_audio_duration(original)
    dur_deg = get_audio_duration(degraded)
    return abs(dur_orig - dur_deg) * 1000 <= tolerance_ms