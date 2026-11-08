"""backend/tests/unit/test_language_router.py

Unit tests for STT Language Router:
- Confirms stored lang_pref routes to fixed hint.
- Confirms unknown customer runs candidate hints concurrently and picks best scored transcript.
- Confirms indic-auto is NEVER called.
"""

from unittest.mock import patch

import pytest
from backend.app.engine.language_router import route_stt, score_transcript

TEST_MENU = [
    {
        "name": "Chocolate Cake",
        "category": "bakery",
        "aliases": ["chocolate cake", "cake"],
    },
    {
        "name": "Paneer Butter Masala",
        "category": "kitchen",
        "aliases": ["paneer butter masala"],
    },
]


@pytest.mark.unit
def test_score_transcript():
    # Transcript with menu items and numbers scores higher than unrelated words
    high_score = score_transcript("ek kilo chocolate cake kal shaam paanch baje", TEST_MENU)
    low_score = score_transcript("random unrelated words hello world", TEST_MENU)
    assert high_score > low_score
    assert high_score > 15.0


@pytest.mark.unit
def test_route_stt_known_customer():
    called_hints = []

    def mock_stt(audio_bytes, lang_hint=None, **kwargs):
        called_hints.append(lang_hint)
        return {"text": "mock transcript", "detected_lang": lang_hint}

    with patch("backend.app.engine.language_router.stt", side_effect=mock_stt):
        # Known Hinglish customer -> hi-IN
        res_hi = route_stt(b"audio", customer_lang_pref="hinglish", menu=TEST_MENU)
        assert res_hi["hint_used"] == "hi-IN"
        assert res_hi["routing_mode"] == "stored_pref"

        # Known English customer -> en-IN
        res_en = route_stt(b"audio", customer_lang_pref="en", menu=TEST_MENU)
        assert res_en["hint_used"] == "en-IN"

        # Known Bengali customer -> bn-IN
        res_bn = route_stt(b"audio", customer_lang_pref="bn", menu=TEST_MENU)
        assert res_bn["hint_used"] == "bn-IN"

    assert "indic-auto" not in called_hints


@pytest.mark.unit
def test_route_stt_unknown_customer_concurrent():
    called_hints = []

    def mock_stt(audio_bytes, lang_hint=None, **kwargs):
        called_hints.append(lang_hint)
        if lang_hint == "hi-IN":
            # Best menu match
            return {"text": "ek kilo chocolate cake kal shaam", "detected_lang": "hi-IN"}
        elif lang_hint == "en-IN":
            return {"text": "something else", "detected_lang": "en-IN"}
        else:
            return {"text": "unmatched text", "detected_lang": "bn-IN"}

    with patch("backend.app.engine.language_router.stt", side_effect=mock_stt):
        res = route_stt(b"audio", customer_lang_pref=None, menu=TEST_MENU)

    assert res["routing_mode"] == "concurrent_candidates"
    assert res["hint_used"] == "hi-IN"
    assert "indic-auto" not in called_hints
    assert set(called_hints) == {"hi-IN", "bn-IN", "en-IN"}
