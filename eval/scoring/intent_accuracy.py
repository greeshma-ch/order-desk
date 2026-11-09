"""Owner intent and entity accuracy scoring."""

from __future__ import annotations

from typing import Any


OWNER_INTENTS = (
    "ACCEPT", "REJECT", "UNAVAILABLE", "READY", "OUT_FOR_DELIVERY",
    "READY_AND_DISPATCH", "DELAY", "RELAY", "LIST", "SUMMARY"
)

OWNER_ENTITIES = (
    "order_ref",
    "item",
    "ready_at",
    "ready_in_minutes",
    "eta_minutes",
    "rider_name",
    "minutes",
    "free_text",
    "list_filter",
)


def score_owner_intent(expected: str | None, predicted: str | None) -> bool:
    """Score owner intent accuracy (exact match)."""
    if expected is None and predicted is None:
        return True
    if expected is None or predicted is None:
        return False
    return expected.upper() == predicted.upper()


def score_owner_entities(
    expected: dict[str, Any],
    predicted: dict[str, Any] | None
) -> dict[str, bool]:
    """Score owner command entity extraction."""
    if predicted is None:
        return {entity: False for entity in OWNER_ENTITIES}

    results = {}
    for entity in OWNER_ENTITIES:
        exp_val = expected.get(entity)
        pred_val = predicted.get(entity)

        if entity in ("ready_in_minutes", "eta_minutes", "minutes"):
            results[entity] = _numeric_match(exp_val, pred_val)
        elif entity in ("ready_at",):
            results[entity] = _time_match(exp_val, pred_val)
        else:
            results[entity] = _string_match(exp_val, pred_val)

    return results


def _numeric_match(expected: Any, predicted: Any, tolerance: float = 0.5) -> bool:
    """Compare numeric values."""
    try:
        exp = float(expected) if expected is not None else None
        pred = float(predicted) if predicted is not None else None
        if exp is None and pred is None:
            return True
        if exp is None or pred is None:
            return False
        return abs(exp - pred) <= tolerance
    except (ValueError, TypeError):
        return False


def _time_match(expected: Any, predicted: Any) -> bool:
    """Compare time strings (normalize formats)."""
    if expected is None and predicted is None:
        return True
    if expected is None or predicted is None:
        return False
    # Normalize: remove spaces, colons, make lowercase
    exp_norm = str(expected).replace(":", "").replace(" ", "").lower()
    pred_norm = str(predicted).replace(":", "").replace(" ", "").lower()
    return exp_norm == pred_norm


def _string_match(expected: Any, predicted: Any) -> bool:
    """Compare strings with normalization."""
    if expected is None and predicted is None:
        return True
    if expected is None or predicted is None:
        return False
    exp_norm = " ".join(str(expected).lower().split())
    pred_norm = " ".join(str(predicted).lower().split())
    return exp_norm == pred_norm


def intent_accuracy_summary(results: list[dict[str, bool]]) -> dict[str, float]:
    """Aggregate intent/entity accuracy across multiple results."""
    if not results:
        return {}

    all_keys = set()
    for r in results:
        all_keys.update(r.keys())

    summary = {}
    for key in all_keys:
        matches = sum(1 for r in results if r.get(key, False))
        summary[key] = matches / len(results)

    return summary