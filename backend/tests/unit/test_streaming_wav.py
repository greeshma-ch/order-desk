import io
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

import pytest
from backend.app.gnani.stt import get_audio_duration
from backend.app.gnani.tts import ensure_wav_container


def build_streaming_wav(
    duration_sec: float = 1.25,
    sample_rate: int = 16000,
    channels: int = 1,
    sampwidth: int = 2,
) -> bytes:
    """Builds a streaming-style WAV file with 0xFFFFFFFF in RIFF and data chunk headers."""
    num_frames = int(duration_sec * sample_rate)
    pcm_bytes = bytearray()
    for _ in range(num_frames * channels):
        pcm_bytes.extend(struct.pack("<h", 1000))  # 16-bit sample

    byte_rate = sample_rate * channels * sampwidth
    block_align = channels * sampwidth
    bits_per_sample = sampwidth * 8

    # RIFF header with 0xFFFFFFFF size
    header = bytearray()
    header.extend(b"RIFF\xff\xff\xff\xffWAVE")
    # fmt chunk
    header.extend(b"fmt ")
    header.extend(struct.pack("<I", 16))  # fmt chunk size
    header.extend(struct.pack("<H", 1))  # format tag 1 = PCM
    header.extend(struct.pack("<H", channels))  # channels
    header.extend(struct.pack("<I", sample_rate))  # sample rate
    header.extend(struct.pack("<I", byte_rate))  # byte rate
    header.extend(struct.pack("<H", block_align))  # block align
    header.extend(struct.pack("<H", bits_per_sample))  # bits per sample
    # data chunk with 0xFFFFFFFF size
    header.extend(b"data\xff\xff\xff\xff")
    header.extend(pcm_bytes)

    return bytes(header)


@pytest.mark.unit
def test_streaming_wav_repair_and_duration_reading():
    """Confirms 0xFFFFFFFF streaming chunk sizes are repaired to exact byte sizes,

    and that Python's wave module reads the true duration correctly.
    """
    target_duration = 1.25
    sample_rate = 16000
    channels = 1
    raw_streaming_wav = build_streaming_wav(
        duration_sec=target_duration,
        sample_rate=sample_rate,
        channels=channels,
    )

    # 1. Verify that before repair, the header has 0xFFFFFFFF
    assert raw_streaming_wav[4:8] == b"\xff\xff\xff\xff"
    assert raw_streaming_wav[40:44] == b"\xff\xff\xff\xff"

    # Python wave before repair reports astronomical frames due to 0xFFFFFFFF
    with wave.open(io.BytesIO(raw_streaming_wav), "rb") as wf:
        bogus_frames = wf.getnframes()
        assert bogus_frames > 1_000_000_000

    # 2. Repair with ensure_wav_container
    repaired_wav = ensure_wav_container(raw_streaming_wav)

    # 3. Verify chunk sizes were repaired
    expected_riff_len = len(repaired_wav) - 8
    expected_data_len = len(repaired_wav) - 44
    actual_riff_len = struct.unpack("<I", repaired_wav[4:8])[0]
    actual_data_len = struct.unpack("<I", repaired_wav[40:44])[0]

    assert actual_riff_len == expected_riff_len
    assert actual_data_len == expected_data_len

    # 4. Verify Python's wave module reads the exact repaired duration
    with wave.open(io.BytesIO(repaired_wav), "rb") as wf:
        assert wf.getframerate() == sample_rate
        assert wf.getnchannels() == channels
        assert wf.getnframes() == int(target_duration * sample_rate)
        wave_duration = round(wf.getnframes() / float(wf.getframerate()), 2)
        assert wave_duration == target_duration

    # 5. Verify get_audio_duration produces the exact duration
    assert get_audio_duration(repaired_wav) == target_duration

    # 6. Verify with ffmpeg / ffprobe if installed on PATH
    ffprobe_bin = shutil.which("ffprobe")
    ffmpeg_bin = shutil.which("ffmpeg")

    if ffprobe_bin:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(repaired_wav)
            tmp_path = Path(tmp.name)

        try:
            cmd = [
                ffprobe_bin,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(tmp_path),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
            ffprobe_duration = round(float(proc.stdout.strip()), 2)
            assert pytest.approx(ffprobe_duration, abs=0.02) == wave_duration
        finally:
            if tmp_path.exists():
                tmp_path.unlink()
    elif ffmpeg_bin:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(repaired_wav)
            tmp_path = Path(tmp.name)

        try:
            cmd = [ffmpeg_bin, "-i", str(tmp_path), "-f", "null", "-"]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            # Find Duration: 00:00:01.25 in stderr
            assert "Duration:" in proc.stderr
            assert "00:00:01.25" in proc.stderr
        finally:
            if tmp_path.exists():
                tmp_path.unlink()


@pytest.mark.unit
def test_header_sample_rate_and_channels_not_hardcoded():
    """Confirms get_audio_duration and ensure_wav_container read sample rate and

    channel count directly from the header, never hard-coded to 16kHz mono.
    """
    # Test stereo (2 channels) at 24000 Hz
    custom_rate = 24000
    custom_channels = 2
    duration = 2.0  # seconds

    streaming_stereo = build_streaming_wav(
        duration_sec=duration,
        sample_rate=custom_rate,
        channels=custom_channels,
    )

    repaired = ensure_wav_container(streaming_stereo)

    with wave.open(io.BytesIO(repaired), "rb") as wf:
        # Header values must be preserved from the stream, not overwritten with 16k mono
        assert wf.getframerate() == custom_rate
        assert wf.getnchannels() == custom_channels
        assert wf.getnframes() == int(duration * custom_rate)

    # get_audio_duration must calculate duration using the header's 24kHz stereo frame size
    computed_duration = get_audio_duration(repaired)
    assert computed_duration == duration
