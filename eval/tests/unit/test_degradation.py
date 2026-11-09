"""Unit tests for audio degradation."""

from __future__ import annotations

import pytest
import wave
import struct
import numpy as np
from io import BytesIO

from eval.audio.degradation import apply_phone_band, get_audio_duration, validate_duration
from eval.audio.noise import apply_noise_at_snr, mix_at_snr, measure_snr_db
from eval.config import EvalConfig


pytestmark = pytest.mark.unit


def make_test_wav(duration_seconds: float = 1.0, sample_rate: int = 16000) -> bytes:
    """Generate a simple test WAV file."""
    n_samples = int(duration_seconds * sample_rate)
    # Generate a simple sine wave
    import math
    samples = [
        int(16000 * math.sin(2 * math.pi * 440 * i / sample_rate))
        for i in range(n_samples)
    ]
    data = struct.pack("<" + "h" * n_samples, *samples)

    output = BytesIO()
    with wave.open(output, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(data)
    return output.getvalue()


class TestDegradation:
    """Tests for phone-band degradation."""

    def test_apply_phone_band_preserves_duration(self):
        """Degradation should preserve duration within tolerance."""
        config = EvalConfig()
        original = make_test_wav(2.0, 16000)

        degraded = apply_phone_band(original, config)

        assert validate_duration(original, degraded, tolerance_ms=50)

    def test_apply_phone_band_changes_sample_rate(self):
        """Output should be 8kHz."""
        config = EvalConfig()
        original = make_test_wav(1.0, 16000)

        degraded = apply_phone_band(original, config)

        import wave
        from io import BytesIO
        with wave.open(BytesIO(degraded), "rb") as wf:
            assert wf.getframerate() == 8000
            assert wf.getnchannels() == 1

    def test_get_audio_duration(self):
        """Duration measurement should be accurate."""
        wav = make_test_wav(1.5, 16000)
        dur = get_audio_duration(wav)
        assert abs(dur - 1.5) < 0.1


class TestNoise:
    """Tests for noise addition at target SNR."""

    def test_mix_at_snr_target(self):
        """Mixed audio should produce valid output with different content."""
        original = make_test_wav(1.0, 16000)
        original_samples = self._read_samples(original)

        for target_snr in [20.0, 10.0, 5.0]:
            noisy = mix_at_snr(original, target_snr, "white")
            noisy_samples = self._read_samples(noisy)

            # Should be valid WAV with same duration
            assert len(noisy_samples) == len(original_samples)

            # Should be different from original (noise added)
            diff = np.mean(np.abs(np.array(noisy_samples) - np.array(original_samples)))
            assert diff > 0.001, f"SNR {target_snr}: output too similar to input"

            # Duration preserved
            import wave
            from io import BytesIO
            with wave.open(BytesIO(noisy), "rb") as wf:
                assert wf.getframerate() == 16000
                assert wf.getnchannels() == 1

    def test_apply_noise_at_snr_clean(self):
        """Clean SNR should return original audio unchanged."""
        original = make_test_wav(1.0, 16000)
        result = apply_noise_at_snr(original, "clean")
        assert result == original

    def test_apply_noise_at_snr_levels(self):
        """All SNR levels should produce output."""
        original = make_test_wav(1.0, 16000)

        for snr in ["20", "10", "5"]:
            result = apply_noise_at_snr(original, snr)
            assert len(result) > 0
            # Should be valid WAV
            import wave
            from io import BytesIO
            with wave.open(BytesIO(result), "rb") as wf:
                assert wf.getframerate() == 16000

    def test_noise_snr_within_tolerance(self):
        """Noise addition should hit target SNR within 1 dB."""
        original = make_test_wav(2.0, 16000)
        original_samples = self._read_samples(original)
        signal_rms = np.sqrt(np.mean(np.array(original_samples) ** 2))

        for target_snr in [20.0, 10.0, 5.0]:
            noisy = mix_at_snr(original, target_snr, "white")
            noisy_samples = self._read_samples(noisy)

            # Measure actual SNR
            noise_samples = noisy_samples - original_samples
            noise_rms = np.sqrt(np.mean(noise_samples ** 2))
            if noise_rms > 0:
                actual_snr = 20 * np.log10(signal_rms / noise_rms)
            else:
                actual_snr = float('inf')

            # Should be within 1 dB of target
            assert abs(actual_snr - target_snr) <= 1.0, \
                f"SNR {target_snr}: actual {actual_snr:.2f} dB, diff {abs(actual_snr - target_snr):.2f} dB"


    def _read_samples(self, wav_bytes: bytes):
        import wave
        from io import BytesIO
        import numpy as np
        with wave.open(BytesIO(wav_bytes), "rb") as wf:
            n_frames = wf.getnframes()
            data = wf.readframes(n_frames)
            import struct
            samples = struct.unpack("<" + "h" * n_frames, data)
            return np.array([s / 32768.0 for s in samples], dtype=np.float32)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])