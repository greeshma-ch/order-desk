"""Unit tests for field accuracy scoring."""

from __future__ import annotations

import pytest

from eval.scoring.field_accuracy import (
    score_order_fields,
    exact_order_accuracy,
    ORDER_FIELDS,
)
from eval.scoring.intent_accuracy import (
    score_owner_intent,
    score_owner_entities,
    OWNER_INTENTS,
    OWNER_ENTITIES,
)


pytestmark = pytest.mark.unit


class TestFieldAccuracy:
    """Tests for order field accuracy."""

    def test_all_fields_match(self):
        """All fields matching should give all True."""
        expected = {
            "item": "chocolate cake",
            "variant": "chocolate",
            "quantity": 1.0,
            "weight_kg": 1.0,
            "date": "tomorrow",
            "time": "17:00",
            "mode": "pickup",
            "address": "",
            "message": "Happy Birthday",
            "modifiers": (),
        }
        predicted = expected.copy()
        results = score_order_fields(expected, predicted)
        assert all(results.values())
        assert exact_order_accuracy(results) is True

    def test_quantity_tolerance(self):
        """Quantity should match within tolerance."""
        expected = {"quantity": 1.5, "weight_kg": 1.5}
        predicted = {"quantity": 1.51, "weight_kg": 1.49}
        results = score_order_fields(expected, predicted)
        assert results["quantity"] is True
        assert results["weight_kg"] is True

    def test_quantity_mismatch(self):
        """Quantity mismatch should be False."""
        expected = {"quantity": 1.0}
        predicted = {"quantity": 2.0}
        results = score_order_fields(expected, predicted)
        assert results["quantity"] is False

    def test_modifiers_set_match(self):
        """Modifiers should match as sets."""
        expected = {"modifiers": ("less_spicy", "no_onion")}
        predicted = {"modifiers": ("no_onion", "less_spicy")}
        results = score_order_fields(expected, predicted)
        assert results["modifiers"] is True

    def test_modifiers_mismatch(self):
        """Modifiers mismatch should be False."""
        expected = {"modifiers": ("less_spicy",)}
        predicted = {"modifiers": ("extra_spicy",)}
        results = score_order_fields(expected, predicted)
        assert results["modifiers"] is False

    def test_string_normalization(self):
        """Strings should match after normalization."""
        expected = {"item": "Chocolate Cake"}
        predicted = {"item": "chocolate cake"}
        results = score_order_fields(expected, predicted)
        assert results["item"] is True

    def test_missing_predicted(self):
        """Missing predicted fields should be False."""
        expected = {"item": "cake", "variant": "chocolate"}
        predicted = {"item": "cake"}
        results = score_order_fields(expected, predicted)
        assert results["item"] is True
        assert results["variant"] is False

    def test_none_predicted(self):
        """None predicted should give all False."""
        expected = {"item": "cake"}
        results = score_order_fields(expected, None)
        assert all(v is False for v in results.values())


class TestIntentAccuracy:
    """Tests for owner intent accuracy."""

    def test_exact_intent_match(self):
        """Exact intent match should be True."""
        assert score_owner_intent("ACCEPT", "ACCEPT") is True
        assert score_owner_intent("READY_AND_DISPATCH", "READY_AND_DISPATCH") is True

    def test_case_insensitive_intent(self):
        """Intent should be case insensitive."""
        assert score_owner_intent("accept", "ACCEPT") is True
        assert score_owner_intent("Accept", "accept") is True

    def test_intent_mismatch(self):
        """Different intent should be False."""
        assert score_owner_intent("ACCEPT", "REJECT") is False
        assert score_owner_intent("READY", "OUT_FOR_DELIVERY") is False

    def test_none_intent(self):
        """None intent handling."""
        assert score_owner_intent(None, None) is True
        assert score_owner_intent("ACCEPT", None) is False
        assert score_owner_intent(None, "ACCEPT") is False


class TestEntityAccuracy:
    """Tests for owner entity extraction."""

    def test_numeric_entities(self):
        """Numeric entities should match within tolerance."""
        expected = {"ready_in_minutes": 20, "eta_minutes": 30}
        predicted = {"ready_in_minutes": 20, "eta_minutes": 30}
        results = score_owner_entities(expected, predicted)
        assert results["ready_in_minutes"] is True
        assert results["eta_minutes"] is True

    def test_time_entity_normalization(self):
        """Time entities should normalize formats."""
        expected = {"ready_at": "17:00"}
        predicted = {"ready_at": "1700"}
        results = score_owner_entities(expected, predicted)
        assert results["ready_at"] is True

    def test_string_entities(self):
        """String entities should normalize."""
        expected = {"order_ref": "Order 12"}
        predicted = {"order_ref": "order 12"}
        results = score_owner_entities(expected, predicted)
        assert results["order_ref"] is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])