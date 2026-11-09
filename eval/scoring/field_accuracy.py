"""Field-level accuracy scoring for orders."""

from __future__ import annotations

from typing import Any


ORDER_FIELDS = (
    "item",
    "variant",
    "quantity",
    "weight_kg",
    "date",
    "time",
    "mode",
    "address",
    "message",
    "modifiers",
)


def score_order_fields(
    expected: dict[str, Any],
    predicted: dict[str, Any] | None
) -> dict[str, bool]:
    """Score per-field accuracy for order parsing.

    Args:
        expected: Ground truth filled slots
        predicted: Parser output fields

    Returns:
        Dict of field_name -> bool (exact match)
    """
    if predicted is None:
        return {field: False for field in ORDER_FIELDS}

    results = {}
    for field in ORDER_FIELDS:
        exp_val = expected.get(field)
        pred_val = predicted.get(field)

        # Handle special cases
        if field in ("quantity", "weight_kg"):
            # Numeric comparison with tolerance
            results[field] = _numeric_match(exp_val, pred_val)
        elif field == "modifiers":
            # Set comparison for modifiers
            results[field] = _modifiers_match(exp_val, pred_val)
        else:
            # String comparison (normalized)
            results[field] = _string_match(exp_val, pred_val)

    return results


def _numeric_match(expected: Any, predicted: Any, tolerance: float = 0.011) -> bool:
    """Compare numeric values with tolerance."""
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


def _modifiers_match(expected: Any, predicted: Any) -> bool:
    """Compare modifier sets."""
    exp_set = set(expected) if expected else set()
    pred_set = set(predicted) if predicted else set()
    return exp_set == pred_set


def _string_match(expected: Any, predicted: Any) -> bool:
    """Compare strings with normalization."""
    if expected is None and predicted is None:
        return True
    if expected is None or predicted is None:
        return False

    # Normalize: lowercase, strip, remove extra spaces
    exp_norm = " ".join(str(expected).lower().split())
    pred_norm = " ".join(str(predicted).lower().split())
    return exp_norm == pred_norm


def exact_order_accuracy(field_results: dict[str, bool]) -> bool:
    """Check if all fields match exactly."""
    return all(field_results.values())


def field_accuracy_summary(field_results: dict[str, bool]) -> dict[str, float]:
    """Compute per-field accuracy rates from multiple results."""
    if not field_results:
        return {}

    # This would be called on aggregated results
    # For single result, just return the bool as float
    return {k: 1.0 if v else 0.0 for k, v in field_results.items()}