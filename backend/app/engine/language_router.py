"""backend/app/engine/language_router.py

Deterministic STT Language Router per SPEC section 11:
- Fixed hints only: hi-IN (Hindi/Hinglish), bn-IN (Bengali/Benglish), en-IN (English)
- Known customer: uses stored lang_pref
- Unknown customer: runs candidate hints (hi-IN, bn-IN, en-IN) concurrently and scores transcripts against menu & lexicon
- NEVER calls indic-auto in production paths
"""

from concurrent.futures import ThreadPoolExecutor
from typing import Any

from backend.app.config import Settings, get_settings
from backend.app.engine.lexicon_loader import get_lexicon
from backend.app.engine.normalizer import normalize_text
from backend.app.engine.parse.order_parser import match_item_in_segment
from backend.app.gnani.stt import stt
from sqlalchemy.orm import Session

# Fixed BCP-47 hint mapping
LANG_PREF_TO_HINT = {
    "en": "en-IN",
    "english": "en-IN",
    "hi": "hi-IN",
    "hindi": "hi-IN",
    "hinglish": "hi-IN",
    "bn": "bn-IN",
    "bengali": "bn-IN",
    "benglish": "bn-IN",
}

HINT_TO_LANG_LABEL = {
    "en-IN": "en",
    "hi-IN": "hinglish",
    "bn-IN": "benglish",
}

CANDIDATE_HINTS = ["hi-IN", "bn-IN", "en-IN"]


def score_transcript(text: str, menu: list[dict[str, Any]]) -> float:
    """Scores transcript match quality against menu items and lexicon vocabulary."""
    norm = normalize_text(text)
    words = norm.split()
    if not words:
        return 0.0

    lex = get_lexicon()
    score = 0.0

    # 1. Menu item matches (+10 each)
    matched_item, match_score = match_item_in_segment(norm, menu)
    if matched_item is not None:
        score += 10.0 + (match_score / 10.0)

    # 2. Number and fraction matches (+3 each)
    for w in words:
        if w in lex.numbers:
            score += 3.0
        elif w in lex.fractions_standalone:
            score += 4.0
        elif w in lex.unit_canonical:
            score += 2.0

    # 3. Time word matches (+3 each)
    for day_info in lex.days.values():
        for alias in day_info.get("aliases", []):
            if alias in norm:
                score += 3.0
    for p_info in lex.periods.values():
        for alias in p_info.get("aliases", []):
            if alias in norm:
                score += 2.0
    for marker in lex.hour_markers:
        if marker in words:
            score += 3.0

    # 4. Modifiers (+3 each)
    for mod_aliases in lex.modifiers.values():
        for alias in mod_aliases:
            if alias in norm:
                score += 3.0

    return score


def route_stt(
    audio_bytes: bytes,
    customer_lang_pref: str | None = None,
    menu: list[dict[str, Any]] | None = None,
    db: Session | None = None,
    source: str = "prod",
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Transcribes audio using fixed language hints only, never indic-auto."""
    if settings is None:
        settings = get_settings()
    menu_catalog = menu or []

    # 1. Known customer with stored preference
    if customer_lang_pref and customer_lang_pref.lower() in LANG_PREF_TO_HINT:
        fixed_hint = LANG_PREF_TO_HINT[customer_lang_pref.lower()]
        res = stt(
            audio_bytes=audio_bytes,
            lang_hint=fixed_hint,
            db=db,
            source=source,
            settings=settings,
        )
        return {
            "text": res["text"],
            "lang": customer_lang_pref.lower(),
            "detected_lang": res["detected_lang"],
            "hint_used": fixed_hint,
            "routing_mode": "stored_pref",
        }

    # 2. Unknown customer: run candidate hints concurrently and score transcripts
    def _call_stt_for_hint(hint: str) -> dict[str, Any]:
        assert hint != "indic-auto", "Production routing must NEVER call indic-auto"
        res = stt(
            audio_bytes=audio_bytes,
            lang_hint=hint,
            db=db,
            source=source,
            settings=settings,
        )
        s = score_transcript(res["text"], menu_catalog)
        return {
            "hint": hint,
            "text": res["text"],
            "detected_lang": res["detected_lang"],
            "score": s,
        }

    with ThreadPoolExecutor(max_workers=3) as executor:
        candidates = list(executor.map(_call_stt_for_hint, CANDIDATE_HINTS))

    # Pick candidate with highest score (tiebreak: hi-IN > en-IN > bn-IN)
    best_candidate = max(candidates, key=lambda c: c["score"])
    chosen_lang = HINT_TO_LANG_LABEL.get(best_candidate["hint"], "hinglish")

    return {
        "text": best_candidate["text"],
        "lang": chosen_lang,
        "detected_lang": best_candidate["detected_lang"],
        "hint_used": best_candidate["hint"],
        "routing_mode": "concurrent_candidates",
        "candidate_scores": {c["hint"]: c["score"] for c in candidates},
    }

