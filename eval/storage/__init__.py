"""Storage: save eval results as JSON files."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from eval.config import EvalConfig
from eval.types import EvalResult
from eval.scoring.aggregation import build_output


def save_results(
    results: list[EvalResult],
    aggregated: dict[str, Any],
    output_path: Path,
    config: EvalConfig,
    credit_usage: dict[str, float] | None = None
) -> None:
    """Save evaluation results to JSON file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Convert results to serializable format
    serializable_results = []
    for r in results:
        serializable_results.append({
            "item_id": r.item_id,
            "language": r.language,
            "config_name": r.config_name,
            "voice": r.voice,
            "snr": r.snr,
            "item_type": r.item_type,
            "duration_seconds": r.duration_seconds,
            "stt_text": r.stt_text,
            "stt_detected_lang": r.stt_detected_lang,
            "stt_duration": r.stt_duration,
            "parsed_fields": r.parsed_fields,
            "parsed_intent": r.parsed_intent,
            "wer": r.wer,
            "cer": r.cer,
            "field_accuracy": r.field_accuracy,
            "intent_accuracy": r.intent_accuracy,
            "entity_accuracy": r.entity_accuracy,
            "exact_match": r.exact_match,
            "error": r.error,
        })

    # Estimate credit usage if not provided
    if credit_usage is None:
        credit_usage = estimate_credit_usage(results)

    output = build_output(results, aggregated, config, credit_usage)
    output["results"] = serializable_results

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)


def estimate_credit_usage(results: list[EvalResult]) -> dict[str, float]:
    """Estimate credit usage from results."""
    total_tts_chars = 0
    total_stt_seconds = 0.0

    for r in results:
        if r.error:
            continue
        # Approximate: original text length for TTS
        total_tts_chars += len(r.stt_text)  # rough proxy
        total_stt_seconds += r.stt_duration

    from eval.config import STT_COST_PER_MINUTE, TTS_COST_PER_1K_CHARS
    tts_credits = (total_tts_chars / 1000.0) * TTS_COST_PER_1K_CHARS
    stt_credits = (total_stt_seconds / 60.0) * STT_COST_PER_MINUTE

    return {
        "tts_chars": total_tts_chars,
        "stt_seconds": total_stt_seconds,
        "tts_credits": tts_credits,
        "stt_credits": stt_credits,
        "total_credits": tts_credits + stt_credits,
    }


def save_schema(schema_path: Path) -> None:
    """Save JSON schema for eval results."""
    schema = {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": "Order Desk Eval Results",
        "type": "object",
        "properties": {
            "run_id": {"type": "string"},
            "started_at": {"type": "string", "format": "date-time"},
            "config": {
                "type": "object",
                "properties": {
                    "languages": {"type": "array", "items": {"type": "string"}},
                    "snr_levels": {"type": "array", "items": {"type": "string"}},
                    "voices": {"type": "object"},
                    "split": {"type": "string"},
                },
                "required": ["languages", "snr_levels", "voices", "split"]
            },
            "summary": {
                "type": "object",
                "properties": {
                    "by_language": {"type": "object"},
                    "by_snr": {"type": "object"},
                    "by_language_snr": {"type": "object"},
                }
            },
            "failures": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "lang": {"type": "string"},
                        "snr": {"type": "string"},
                        "item_type": {"type": "string"},
                        "expected_text": {"type": "string"},
                        "stt_text": {"type": "string"},
                        "error_type": {"type": "string"},
                        "expected_field": {"type": ["string", "null"]},
                        "predicted_field": {"type": ["string", "null"]},
                    },
                    "required": ["lang", "snr", "item_type", "error_type"]
                }
            },
            "credit_usage": {
                "type": "object",
                "properties": {
                    "tts_chars": {"type": "integer"},
                    "stt_seconds": {"type": "number"},
                    "tts_credits": {"type": "number"},
                    "stt_credits": {"type": "number"},
                    "total_credits": {"type": "number"},
                },
                "required": ["tts_chars", "stt_seconds", "tts_credits", "stt_credits", "total_credits"]
            },
            "results": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "item_id": {"type": "string"},
                        "language": {"type": "string"},
                        "config_name": {"type": "string"},
                        "voice": {"type": "string"},
                        "snr": {"type": "string"},
                        "item_type": {"type": "string"},
                        "duration_seconds": {"type": "number"},
                        "stt_text": {"type": "string"},
                        "stt_detected_lang": {"type": "string"},
                        "stt_duration": {"type": "number"},
                        "parsed_fields": {"type": ["object", "null"]},
                        "parsed_intent": {"type": ["string", "null"]},
                        "wer": {"type": ["number", "null"]},
                        "cer": {"type": ["number", "null"]},
                        "field_accuracy": {"type": ["object", "null"]},
                        "intent_accuracy": {"type": ["boolean", "null"]},
                        "entity_accuracy": {"type": ["object", "null"]},
                        "exact_match": {"type": ["boolean", "null"]},
                        "error": {"type": ["string", "null"]},
                    },
                    "required": ["item_id", "language", "config_name", "voice", "snr", "item_type"]
                }
            }
        },
        "required": ["run_id", "started_at", "config", "summary", "failures", "credit_usage", "results"]
    }

    schema_path.parent.mkdir(parents=True, exist_ok=True)
    with open(schema_path, "w", encoding="utf-8") as f:
        json.dump(schema, f, indent=2)


def load_latest(results_dir: Path) -> dict[str, Any] | None:
    """Load latest eval results."""
    latest_path = results_dir / "latest.json"
    if not latest_path.exists():
        return None
    with open(latest_path, encoding="utf-8") as f:
        return json.load(f)