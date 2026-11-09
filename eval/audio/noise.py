"""Synthetic noise generation and SNR mixing."""

from __future__ import annotations

import math
import random
import struct
import wave
from io import BytesIO
from pathlib import Path

import numpy as np

from eval.config import EvalConfig, SNRLevel


NoiseType = str  # "white", "pink", "brown"


def generate_noise(
    duration_seconds: float,
    sample_rate: int,
    noise_type: NoiseType = "white",
    rng: random.Random | None = None
) -> np.ndarray:
    """Generate synthetic noise of specified type.

    Args:
        duration_seconds: Length of noise
        sample_rate: Sample rate (Hz)
        noise_type: "white", "pink", or "brown"
        rng: Random number generator

    Returns:
        Noise samples as float32 array [-1, 1]
    """
    if rng is None:
        rng = random.Random()

    n_samples = int(duration_seconds * sample_rate)

    if noise_type == "white":
        # White noise: flat spectral density
        noise = np.array([rng.uniform(-1, 1) for _ in range(n_samples)], dtype=np.float32)

    elif noise_type == "pink":
        # Pink noise: 1/f spectral density (Voss-McCartney algorithm)
        noise = _generate_pink_noise(n_samples, rng)

    elif noise_type == "brown":
        # Brown noise: 1/f^2 spectral density (random walk)
        noise = _generate_brown_noise(n_samples, rng)

    else:
        raise ValueError(f"Unknown noise type: {noise_type}")

    return noise


def _generate_pink_noise(n_samples: int, rng: random.Random) -> np.ndarray:
    """Generate pink noise using Voss-McCartney algorithm."""
    # Number of octaves
    n_octaves = 16
    rows = np.zeros((n_octaves, n_samples), dtype=np.float32)

    for i in range(n_octaves):
        # Update rate halves each octave
        update_every = 2 ** i
        for j in range(0, n_samples, update_every):
            val = rng.uniform(-1, 1)
            rows[i, j:min(j + update_every, n_samples)] = val

    # Sum and normalize
    pink = rows.sum(axis=0)
    pink = pink / np.max(np.abs(pink)) if np.max(np.abs(pink)) > 0 else pink
    return pink.astype(np.float32)


def _generate_brown_noise(n_samples: int, rng: random.Random) -> np.ndarray:
    """Generate brown noise (random walk)."""
    steps = np.array([rng.uniform(-0.01, 0.01) for _ in range(n_samples)], dtype=np.float32)
    brown = np.cumsum(steps)
    # Normalize
    brown = brown / np.max(np.abs(brown)) if np.max(np.abs(brown)) > 0 else brown
    return brown.astype(np.float32)


def measure_rms(samples: np.ndarray) -> float:
    """Measure RMS level of audio samples."""
    return float(np.sqrt(np.mean(samples.astype(np.float64) ** 2)))


def measure_snr_db(signal: np.ndarray, noise: np.ndarray) -> float:
    """Measure SNR in dB between signal and noise."""
    sig_rms = measure_rms(signal)
    noise_rms = measure_rms(noise)
    if noise_rms == 0:
        return float("inf")
    return 20 * math.log10(sig_rms / noise_rms)


def mix_at_snr(
    signal_wav: bytes,
    target_snr_db: float,
    noise_type: NoiseType = "white",
    rng: random.Random | None = None
) -> bytes:
    """Mix signal with noise at target SNR.

    Args:
        signal_wav: Clean signal as WAV bytes
        target_snr_db: Target SNR in dB (e.g., 20, 10, 5)
        noise_type: Type of noise to add
        rng: Random number generator

    Returns:
        Noisy WAV bytes
    """
    if rng is None:
        rng = random.Random()

    # Read signal
    with wave.open(BytesIO(signal_wav), "rb") as wf:
        n_channels = wf.getnchannels()
        sample_width = wf.getsampwidth()
        sample_rate = wf.getframerate()
        n_frames = wf.getnframes()
        signal_bytes = wf.readframes(n_frames)

    # Convert to float array
    if sample_width == 2:
        fmt = "<" + "h" * n_frames * n_channels
        signal = np.array(struct.unpack(fmt, signal_bytes), dtype=np.float32) / 32768.0
    else:
        raise ValueError(f"Unsupported sample width: {sample_width}")

    if n_channels > 1:
        signal = signal.reshape(-1, n_channels).mean(axis=1)  # Mono

    # Generate noise
    duration = n_frames / sample_rate
    noise = generate_noise(duration, sample_rate, noise_type, rng)

    # Scale noise to achieve target SNR
    sig_rms = measure_rms(signal)
    if sig_rms == 0:
        return signal_wav

    target_noise_rms = sig_rms / (10 ** (target_snr_db / 20))
    noise_rms = measure_rms(noise)
    if noise_rms > 0:
        noise = noise * (target_noise_rms / noise_rms)

    # Mix
    mixed = signal + noise
    # Clamp to [-1, 1]
    mixed = np.clip(mixed, -1.0, 1.0)

    # Convert back to int16
    mixed_int16 = (mixed * 32767).astype(np.int16)

    # Write WAV
    output = BytesIO()
    with wave.open(output, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(mixed_int16.tobytes())

    return output.getvalue()


def parse_snr_level(snr: SNRLevel) -> float | None:
    """Parse SNR level string to float dB. Returns None for 'clean'."""
    if snr == "clean":
        return None
    return float(snr)


def apply_noise_at_snr(
    signal_wav: bytes,
    snr: SNRLevel,
    noise_type: NoiseType = "white",
    rng: random.Random | None = None
) -> bytes:
    """Apply noise at specified SNR level.

    Args:
        signal_wav: Clean signal WAV bytes
        snr: SNR level ("clean", "20", "10", "5")
        noise_type: Noise type
        rng: Random number generator

    Returns:
        Noisy WAV bytes (or original if snr="clean")
    """
    target_db = parse_snr_level(snr)
    if target_db is None:
        return signal_wav

    return mix_at_snr(signal_wav, target_db, noise_type, rng)