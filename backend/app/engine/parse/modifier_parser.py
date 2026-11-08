"""backend/app/engine/parse/modifier_parser.py

Deterministic modifier extraction (spiciness, dietary exclusions, extras).
"""

import re

from backend.app.engine.lexicon_loader import get_lexicon
from backend.app.engine.normalizer import normalize_text


def parse_modifiers(text: str) -> list[str]:
    """Finds all modifier canonical keys matching the utterance."""
    lex = get_lexicon()
    s = normalize_text(text)

    found_modifiers = []

    for mod_canonical, aliases in lex.modifiers.items():
        matched = False
        for alias in aliases:
            # Word boundary search for multi-word or single-word alias
            pattern = r"(?:\b|\s)" + re.escape(alias) + r"(?:\b|\s|$)"
            if re.search(pattern, s, re.IGNORECASE):
                matched = True
                break
        if matched and mod_canonical not in found_modifiers:
            found_modifiers.append(mod_canonical)

    # Coordinated exclusion handling (e.g. "bina pyaz lehsun", "without onion or garlic")
    if re.search(r"\b(?:bina|without|chada|ছাড়া|बिना)\b", s):
        if (
            re.search(r"\b(?:pyaaz|pyaz|onion|प्याज|পেঁয়াজ)\b", s)
            and "no_onion" not in found_modifiers
        ):
            found_modifiers.append("no_onion")
        if re.search(r"\b(?:lehsun|garlic|लहसुन|রসুন)\b", s) and "no_garlic" not in found_modifiers:
            found_modifiers.append("no_garlic")

    return found_modifiers
