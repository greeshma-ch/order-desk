"""Results aggregation and failure analysis."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, asdict
from typing import Any

from eval.config import Language, SNRLevel
from eval.types import EvalResult


@dataclass
class AggregatedMetrics:
    """Aggregated metrics for a language × SNR slice."""
    language: Language
    snr: SNRLevel
    n_items: int
    n_orders: int
    n_owner_commands: int

    # WER/CER
    wer_mean: float
    cer_mean: float

    # Field accuracy (orders only)
    field_accuracy: dict[str, float]

    # Intent/entity accuracy (owner commands only)
    intent_accuracy: float
    entity_accuracy: dict[str, float]

    # Exact order accuracy
    exact_order_accuracy: float


@dataclass
class FailureExample:
    """A single failure example for the 'where it fails' list."""
    language: Language
    snr: SNRLevel
    item_type: str
    expected_text: str
    stt_text: str
    error_type: str  # "wer", "field:item", "intent", etc.
    expected_field: str | None = None
    predicted_field: str | None = None


def aggregate_results(results: list[EvalResult]) -> dict[str, Any]:
    """Aggregate results by language × SNR."""
    # Group by language × SNR × item_type
    groups: dict[tuple[Language, SNRLevel, str], list[EvalResult]] = defaultdict(list)

    for r in results:
        if r.error:
            continue
        groups[(r.language, r.snr, r.item_type)].append(r)

    # Compute metrics per group
    by_language_snr: dict[tuple[Language, SNRLevel], AggregatedMetrics] = {}

    for (lang, snr, item_type), group in groups.items():
        if not group:
            continue

        n_items = len(group)
        n_orders = sum(1 for r in group if r.item_type == "order")
        n_owner = sum(1 for r in group if r.item_type == "owner_command")

        # WER/CER
        wers = [r.wer for r in group if r.wer is not None]
        cers = [r.cer for r in group if r.cer is not None]
        wer_mean = sum(wers) / len(wers) if wers else 0.0
        cer_mean = sum(cers) / len(cers) if cers else 0.0

        # Field accuracy (orders)
        field_acc: dict[str, float] = {}
        if n_orders > 0:
            field_keys = set()
            for r in group:
                if r.field_accuracy:
                    field_keys.update(r.field_accuracy.keys())
            for key in field_keys:
                matches = sum(1 for r in group if r.field_accuracy and r.field_accuracy.get(key, False))
                field_acc[key] = matches / n_orders

        # Intent/entity accuracy (owner commands)
        intent_acc = 0.0
        entity_acc: dict[str, float] = {}
        if n_owner > 0:
            intent_matches = sum(1 for r in group if r.intent_accuracy)
            intent_acc = intent_matches / n_owner

            entity_keys = set()
            for r in group:
                # Would need entity accuracy per result
                pass

        # Exact order accuracy
        exact_matches = sum(1 for r in group if r.exact_match)
        exact_acc = exact_matches / n_orders if n_orders > 0 else 0.0

        by_language_snr[(lang, snr)] = AggregatedMetrics(
            language=lang,
            snr=snr,
            n_items=n_items,
            n_orders=n_orders,
            n_owner_commands=n_owner,
            wer_mean=wer_mean,
            cer_mean=cer_mean,
            field_accuracy=field_acc,
            intent_accuracy=intent_acc,
            entity_accuracy=entity_acc,
            exact_order_accuracy=exact_acc
        )

    # Build summary structure
    summary = {
        "by_language": {},
        "by_snr": {},
        "by_language_snr": {},
    }

    for (lang, snr), metrics in by_language_snr.items():
        key = f"{lang}_{snr}"
        summary["by_language_snr"][key] = asdict(metrics)

        # By language
        if lang not in summary["by_language"]:
            summary["by_language"][lang] = {
                "wer": 0.0, "cer": 0.0, "field_accuracy": {},
                "intent_accuracy": 0.0, "exact_order_accuracy": 0.0,
                "n_items": 0
            }
        lang_sum = summary["by_language"][lang]
        lang_sum["n_items"] += metrics.n_items
        # Weighted average
        lang_sum["wer"] = (lang_sum["wer"] * (lang_sum["n_items"] - metrics.n_items) +
                           metrics.wer_mean * metrics.n_items) / lang_sum["n_items"]
        lang_sum["cer"] = (lang_sum["cer"] * (lang_sum["n_items"] - metrics.n_items) +
                           metrics.cer_mean * metrics.n_items) / lang_sum["n_items"]

        # By SNR
        if snr not in summary["by_snr"]:
            summary["by_snr"][snr] = {
                "wer": 0.0, "cer": 0.0, "n_items": 0
            }
        snr_sum = summary["by_snr"][snr]
        snr_sum["n_items"] += metrics.n_items
        snr_sum["wer"] = (snr_sum["wer"] * (snr_sum["n_items"] - metrics.n_items) +
                          metrics.wer_mean * metrics.n_items) / snr_sum["n_items"]
        snr_sum["cer"] = (snr_sum["cer"] * (snr_sum["n_items"] - metrics.n_items) +
                          metrics.cer_mean * metrics.n_items) / snr_sum["n_items"]

    return summary


def collect_failures(results: list[EvalResult], max_per_category: int = 10) -> list[FailureExample]:
    """Collect representative failure examples."""
    failures = []

    for r in results:
        if r.error:
            failures.append(FailureExample(
                language=r.language,
                snr=r.snr,
                item_type=r.item_type,
                expected_text=r.clean_text if hasattr(r, 'clean_text') else "",
                stt_text=r.stt_text,
                error_type="pipeline_error",
                expected_field=None,
                predicted_field=None
            ))
            continue

        # High WER
        if r.wer is not None and r.wer > 0.3:
            failures.append(FailureExample(
                language=r.language,
                snr=r.snr,
                item_type=r.item_type,
                expected_text=r.clean_text if hasattr(r, 'clean_text') else "",
                stt_text=r.stt_text,
                error_type="high_wer"
            ))

        # Field failures
        if r.field_accuracy:
            for field, matched in r.field_accuracy.items():
                if not matched:
                    failures.append(FailureExample(
                        language=r.language,
                        snr=r.snr,
                        item_type=r.item_type,
                        expected_text=r.clean_text if hasattr(r, 'clean_text') else "",
                        stt_text=r.stt_text,
                        error_type=f"field:{field}"
                    ))

        # Intent failures
        if r.intent_accuracy is not None and not r.intent_accuracy:
            failures.append(FailureExample(
                language=r.language,
                snr=r.snr,
                item_type=r.item_type,
                expected_text=r.clean_text if hasattr(r, 'clean_text') else "",
                stt_text=r.stt_text,
                error_type="intent"
            ))

    # Deduplicate and limit per category
    seen = set()
    unique = []
    for f in failures:
        key = (f.language, f.snr, f.error_type, f.expected_text[:50])
        if key not in seen:
            seen.add(key)
            unique.append(f)

    # Limit per category
    by_cat: dict[str, list[FailureExample]] = defaultdict(list)
    for f in unique:
        by_cat[f.error_type].append(f)

    limited = []
    for cat, items in by_cat.items():
        limited.extend(items[:max_per_category])

    return limited


def build_output(
    results: list[EvalResult],
    aggregated: dict[str, Any],
    config: Any,
    credit_usage: dict[str, float]
) -> dict[str, Any]:
    """Build final JSON output for /api/eval/latest."""
    failures = collect_failures(results)

    return {
        "run_id": f"eval_{int(__import__('time').time())}",
        "started_at": __import__('datetime').datetime.utcnow().isoformat() + "Z",
        "config": {
            "languages": list(config.languages),
            "snr_levels": list(config.snr_levels),
            "voices": {k: list(v) for k, v in config.voices.items()},
            "split": "test",
        },
        "summary": aggregated,
        "failures": [
            {
                "lang": f.language,
                "snr": f.snr,
                "item_type": f.item_type,
                "expected_text": f.expected_text,
                "stt_text": f.stt_text,
                "error_type": f.error_type,
                "expected_field": f.expected_field,
                "predicted_field": f.predicted_field,
            }
            for f in failures
        ],
        "credit_usage": credit_usage,
    }