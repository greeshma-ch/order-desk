"""backend/app/engine/normalizer.py

Deterministic text normalisation per SPEC section 11:
- Unicode NFC normalization
- Lowercase Latin text
- Strip unnecessary punctuation while preserving time colons ('5:00') and decimal points ('1.5')
- Unify Devanagari (०-९) and Bengali (০-৯) digits to standard ASCII digits (0-9)
- Normalise known STT spelling variants (e.g. 'ठीका' -> 'तीखा')
"""

import re
import unicodedata

# Mapping Devanagari and Bengali script digits to ASCII
INDIC_DIGIT_MAP = {
    # Devanagari: ०-९
    "०": "0",
    "१": "1",
    "२": "2",
    "३": "3",
    "४": "4",
    "५": "5",
    "६": "6",
    "७": "7",
    "८": "8",
    "९": "9",
    # Bengali: ০-৯
    "০": "0",
    "১": "1",
    "২": "2",
    "৩": "3",
    "৪": "4",
    "৫": "5",
    "৬": "6",
    "৭": "7",
    "৮": "8",
    "৯": "9",
}

# Known STT substitutions / errors observed in Phase 0 spikes
STT_ALIASES = {
    "ठीका": "तीखा",
    "अढ़ाई": "ढाई",
    "वेनेला": "वनीला",
    "চকোলেট": "চকলেট",
}


def normalize_digits(text: str) -> str:
    """Replaces Devanagari and Bengali digits with ASCII 0-9."""
    res = []
    for char in text:
        res.append(INDIC_DIGIT_MAP.get(char, char))
    return "".join(res)


def normalize_text(text: str) -> str:
    """Normalizes input utterance text for parsing."""
    if not text:
        return ""

    # 1. Unicode NFC
    s = unicodedata.normalize("NFC", text)

    # 2. Lowercase Latin characters
    s = s.lower()

    # 3. Unify Indic digits to ASCII
    s = normalize_digits(s)

    # 4. Apply known STT variant replacements
    for old, new in STT_ALIASES.items():
        s = s.replace(old, new)

    # 5. Clean punctuation:
    # Preserve colons only if flanked by digits (e.g. 5:00)
    # Preserve periods only if flanked by digits (e.g. 1.5)
    # Replace other punctuation (Unicode P* category) with spaces so Indic combining marks (Mn, Mc) are preserved
    s = re.sub(r"(?<=\d):(?=\d)", "__COLON__", s)
    s = re.sub(r"(?<=\d)\.(?=\d)", "__DOT__", s)

    chars = []
    for c in s:
        cat = unicodedata.category(c)
        if cat.startswith("P") or cat.startswith("S"):
            if c not in ("_",):
                chars.append(" ")
            else:
                chars.append(c)
        else:
            chars.append(c)
    s = "".join(chars)

    # Restore protected symbols
    s = s.replace("__COLON__", ":").replace("__DOT__", ".")

    # 6. Normalize whitespace
    s = re.sub(r"\s+", " ", s).strip()

    return s
