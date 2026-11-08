#!/usr/bin/env python3
"""scripts/spike_languages.py

Phase 0 Language & Speech Spike:
1. Tests STT under indic-auto vs fixed language codes (hi-IN, bn-IN, en-IN).
2. Speaks 10 mixed sentences via Timbre to WAV files.
3. Reports transcripts, detected language codes, pronunciation notes, and credit costs.
"""

import argparse
import io
import math
import struct
import sys
import time
import wave
from pathlib import Path

import jiwer

# Ensure UTF-8 output on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Add project root to sys.path
root_dir = Path(__file__).resolve().parents[1]
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from backend.app.config import get_settings
from backend.app.db.session import SessionLocal
from backend.app.gnani.ledger import get_credit_summary
from backend.app.gnani.stt import stt
from backend.app.gnani.tts import tts

SPIKE_SENTENCES = [
    {
        "id": "hinglish_1",
        "lang": "hinglish",
        "voice": "Poorvi",
        "text": "Aapka ek kilo chocolate cake confirm ho gaya hai, kal shaam paanch baje ready ho jayega.",
    },
    {
        "id": "hinglish_2",
        "lang": "hinglish",
        "voice": "Poorvi",
        "text": "Bhaiya do paneer butter masala aur char butter naan ka order note kar lijiye.",
    },
    {
        "id": "hinglish_3",
        "lang": "hinglish",
        "voice": "Poorvi",
        "text": "Delivery boy nikal chuka hai, agle bees minute mein aapke location par pahunch jayega.",
    },
    {
        "id": "benglish_1",
        "lang": "benglish",
        "voice": "Kirra",
        "text": "Apnar ek kg chocolate cake order confirm hoye geche, kal dupure delivery hobe.",
    },
    {
        "id": "benglish_2",
        "lang": "benglish",
        "voice": "Kirra",
        "text": "Duto chicken roll ar ekta cold drinks, jhal ektu kom deben.",
    },
    {
        "id": "hi_1",
        "lang": "hi",
        "voice": "Poorvi",
        "text": "डेढ़ किलो वनीला केक परसों सुबह ग्यारह बजे तैयार हो जाएगा।",
    },
    {
        "id": "hi_2",
        "lang": "hi",
        "voice": "Poorvi",
        "text": "ऑर्डर तैयार है, डिलीवरी बॉय बीस मिनट में पहुँच जाएगा।",
    },
    {
        "id": "bn_1",
        "lang": "bn",
        "voice": "Kirra",
        "text": "আমার আড়াই কেজি চকলেট কেক লাগবে, কাল বিকেল পাঁচটায়।",
    },
    {
        "id": "bn_2",
        "lang": "bn",
        "voice": "Kirra",
        "text": "দুটো পরোটা আর একটা ডিমের কারি, ঝাল কম।",
    },
    {
        "id": "en_1",
        "lang": "en",
        "voice": "Kaveri",
        "text": "Your order for two plates of momos has been confirmed and is being prepared.",
    },
]


def create_dummy_wav(duration_sec: float = 1.5, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        num_samples = int(duration_sec * sample_rate)
        for i in range(num_samples):
            sample = int(
                32767.0 * 0.4 * math.sin(2.0 * math.pi * 440.0 * i / sample_rate)
            )
            wf.writeframesraw(struct.pack("<h", sample))
    return buf.getvalue()


def run_tts_spike(output_dir: Path, db, settings, mock: bool = False):
    output_dir.mkdir(parents=True, exist_ok=True)
    print("\n--- Running TTS Spike (10 sentences) ---")
    results = []

    for item in SPIKE_SENTENCES:
        out_file = output_dir / f"{item['id']}.wav"
        print(
            f"Synthesizing [{item['lang']}] ({item['voice']}): '{item['text'][:40]}...'"
        )
        start_t = time.perf_counter()

        if mock:
            wav_bytes = create_dummy_wav(1.2)
        else:
            wav_bytes = tts(
                text=item["text"],
                lang=item["lang"],
                voice=item["voice"],
                db=db,
                source="spike",
                settings=settings,
            )

        elapsed = time.perf_counter() - start_t
        out_file.write_bytes(wav_bytes)
        print(f" -> Saved {len(wav_bytes)} bytes in {elapsed:.2f}s to {out_file.name}")
        results.append(
            {
                "id": item["id"],
                "lang": item["lang"],
                "chars": len(item["text"]),
                "size": len(wav_bytes),
                "latency": elapsed,
            }
        )

    return results


def infer_lang_from_filename(filename: str) -> tuple[str, str]:
    """Infers (lang_label, fixed_bcp47_hint) from filename.

    Expected filename pattern: <lang>_<id>.wav (e.g. hi_01.wav, bn_clip.wav, hinglish_02.wav)
    """
    stem = Path(filename.lower()).stem
    prefix = stem.split("_")[0] if "_" in stem else stem

    if prefix in ("hinglish", "hi", "hindi"):
        return (prefix, "hi-IN")
    if prefix in ("benglish", "bn", "bengali"):
        return (prefix, "bn-IN")
    if prefix in ("en", "english"):
        return (prefix, "en-IN")
    return ("unknown", "hi-IN")


def run_stt_spike(audio_dir: Path, db, settings, mock: bool = False):
    print(f"\n--- Running STT Spike on clips in {audio_dir} ---")
    clips = sorted(audio_dir.glob("*.wav"))
    if not clips:
        print(
            f"No .wav clips found in {audio_dir}. Using synthetic clips for demonstration."
        )
        audio_dir.mkdir(parents=True, exist_ok=True)
        sample = audio_dir / "hi_sample_synthetic.wav"
        if not sample.exists():
            sample.write_bytes(create_dummy_wav(2.0))
        clips = [sample]

    results = []
    print(f"Found {len(clips)} clip(s) to transcribe.\n")

    for clip in clips:
        audio_bytes = clip.read_bytes()
        lang_label, fixed_hint = infer_lang_from_filename(clip.name)
        print(
            f"Clip: {clip.name} ({len(audio_bytes)} bytes) [Label: {lang_label}, Fixed hint: {fixed_hint}]"
        )

        # Check for optional reference text file (<clip>.txt)
        ref_file = clip.with_suffix(".txt")
        ref_text: str | None = None
        if ref_file.exists():
            ref_text = ref_file.read_text(encoding="utf-8").strip()
            print(f"  Reference   : '{ref_text}'")

        if mock:
            res_auto = {
                "text": f"mock transcript for {clip.name}",
                "detected_lang": "indic-auto",
            }
            res_fixed = {
                "text": f"mock fixed transcript for {clip.name}",
                "detected_lang": fixed_hint,
            }
        else:
            res_auto = stt(
                audio_bytes=audio_bytes,
                lang_hint="indic-auto",
                db=db,
                source="spike",
                settings=settings,
            )
            res_fixed = stt(
                audio_bytes=audio_bytes,
                lang_hint=fixed_hint,
                db=db,
                source="spike",
                settings=settings,
            )

        auto_metrics_str = ""
        fixed_metrics_str = ""
        auto_wer = None
        auto_cer = None
        fixed_wer = None
        fixed_cer = None

        if ref_text:
            auto_wer = jiwer.wer(ref_text, res_auto["text"])
            auto_cer = jiwer.cer(ref_text, res_auto["text"])
            fixed_wer = jiwer.wer(ref_text, res_fixed["text"])
            fixed_cer = jiwer.cer(ref_text, res_fixed["text"])
            auto_metrics_str = f" | WER: {auto_wer * 100:.2f}%, CER: {auto_cer * 100:.2f}%"
            fixed_metrics_str = f" | WER: {fixed_wer * 100:.2f}%, CER: {fixed_cer * 100:.2f}%"

        print(
            f"  indic-auto  -> detected_language_code: {res_auto['detected_lang']} | text: '{res_auto['text']}'{auto_metrics_str}"
        )
        print(
            f"  fixed({fixed_hint}) -> detected_language_code: {res_fixed['detected_lang']} | text: '{res_fixed['text']}'{fixed_metrics_str}\n"
        )
        results.append(
            {
                "clip": clip.name,
                "label": lang_label,
                "hint": fixed_hint,
                "reference": ref_text,
                "auto": res_auto,
                "fixed": res_fixed,
                "auto_wer": auto_wer,
                "auto_cer": auto_cer,
                "fixed_wer": fixed_wer,
                "fixed_cer": fixed_cer,
            }
        )

    return results


def main():
    parser = argparse.ArgumentParser(
        description="Phase 0 Language & Speech Spike Runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # 1. Run STT on your own recorded audio clips:
  python scripts/spike_languages.py --audio-dir my_recordings --stt-only

  # 2. Run only the 10-sentence Timbre TTS synthesis:
  python scripts/spike_languages.py --tts-only

  # 3. Dry-run mock test without spending credits:
  python scripts/spike_languages.py --mock
""",
    )
    parser.add_argument(
        "--audio-dir",
        type=str,
        default="scripts/spike_audio",
        help="Folder containing recorded .wav clips (named <lang>_<id>.wav)",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="scripts/spike_output",
        help="Folder to save generated TTS .wav files",
    )
    parser.add_argument(
        "--stt-only",
        "--skip-tts",
        action="store_true",
        help="Run STT spike on clips in --audio-dir without running TTS",
    )
    parser.add_argument(
        "--tts-only",
        "--skip-stt",
        action="store_true",
        help="Run TTS synthesis spike only",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Mock Gnani calls for dry-run (zero credit consumption)",
    )
    args = parser.parse_args()

    settings = get_settings()
    is_mock = (
        args.mock
        or not settings.GNANI_API_KEY_ID
        or settings.GNANI_API_KEY_ID.startswith("test_")
    )
    if is_mock:
        print(
            "[Notice] Running in MOCK mode (GNANI_API_KEY_ID not configured or --mock passed)"
        )

    db = SessionLocal()
    try:
        audio_dir = Path(args.audio_dir)
        output_dir = Path(args.output_dir)

        # 1. TTS spike (unless --stt-only)
        if not args.stt_only:
            run_tts_spike(output_dir, db, settings, mock=is_mock)

        # 2. STT spike (unless --tts-only)
        if not args.tts_only:
            # If user didn't specify custom audio-dir and ran full spike, evaluate output_dir or audio_dir
            target_dir = (
                audio_dir if (args.stt_only or audio_dir.exists()) else output_dir
            )
            run_stt_spike(target_dir, db, settings, mock=is_mock)

        # 3. Credit ledger summary
        summary = get_credit_summary(db, settings)
        print("\n--- Credit Ledger Summary After Spike ---")
        print(f"Total spent (live): {summary['total_spent']} credits")
        print(f"Remaining budget:   {summary['remaining']} credits")
        print(f"Dashboard balance:  {summary['dashboard_balance']}")
        print(f"Activity by source: {summary['spent_by_source']}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
