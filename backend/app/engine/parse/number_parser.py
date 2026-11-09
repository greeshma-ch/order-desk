"""backend/app/engine/parse/number_parser.py

Deterministic number, fraction, and unit quantity parsing.
"""

from typing import Any

from backend.app.engine.lexicon_loader import get_lexicon
from backend.app.engine.normalizer import normalize_text


def parse_number(token: str) -> float | None:
    """Parses a single number token or word into float/int, or None if not a number."""
    if not token:
        return None
    s = normalize_text(token).strip()
    try:
        return float(s)
    except ValueError:
        pass
    lex = get_lexicon()
    if s in lex.numbers:
        return float(lex.numbers[s])
    if s in lex.fractions_standalone:
        return float(lex.fractions_standalone[s])
    return None


def parse_quantity_and_unit(text: str) -> dict[str, Any]:
    """Extracts quantities, weights (kg/gram), and units from normalized text.

    Returns dict containing:
      - 'weight_kg': float | None
      - 'weight_gram': int | None
      - 'quantity': int | None
      - 'unit': str | None ('kg', 'gram', 'piece', 'plate')
      - 'spans': list of (start, end) token indices matched
    """
    lex = get_lexicon()
    s = normalize_text(text)
    words = s.split()
    n = len(words)

    result: dict[str, Any] = {
        "weight_kg": None,
        "weight_gram": None,
        "quantity": None,
        "unit": None,
        "matched_words": [],
    }

    if not words:
        return result

    i = 0
    while i < n:
        # Check for multi-word fractions/numbers first
        val: float | None = None
        matched_len = 0

        # Check 4-word, 3-word, 2-word, 1-word phrases
        for k in range(min(4, n - i), 0, -1):
            phrase = " ".join(words[i : i + k])

            # 1. Standalone fractions (e.g. 'one and a half', 'three quarters', 'half a', 'dhai sau')
            if phrase in lex.fractions_standalone:
                val = lex.fractions_standalone[phrase]
                matched_len = k
                break

            # 2. Standalone numbers
            if phrase in lex.numbers:
                val = float(lex.numbers[phrase])
                matched_len = k
                break

            # 3. Direct numeric float or int (e.g. '1.5', '2', '250')
            try:
                val = float(phrase)
                matched_len = k
                break
            except ValueError:
                pass

            # 4. Prefix fractions modifying next word (e.g. 'paune do', 'sawa kilo', 'sade teen')
            if phrase in lex.fraction_prefixes and (i + k) < n:
                prefix_info = lex.fraction_prefixes[phrase]
                next_word = words[i + k]
                next_val = None

                # Check if next word is a unit (e.g. 'sawa kilo' -> default_val = 1.25)
                if next_word in lex.unit_canonical:
                    val = prefix_info.get("default_val", 1.25)
                    matched_len = k
                    break

                if next_word in lex.numbers:
                    next_val = lex.numbers[next_word]
                else:
                    try:
                        next_val = float(next_word)
                    except ValueError:
                        pass

                if next_val is not None:
                    mode = prefix_info.get("mode", "add")
                    delta = prefix_info.get("val", 0.25)
                    if mode == "add":
                        val = next_val + delta
                    elif mode == "subtract":
                        val = next_val - delta
                    matched_len = k + 1
                    break

        if val is not None:
            # Check if this number is actually part of a time expression (e.g. '5 baje', '5:00', '11 am')
            if (i + matched_len) < n and words[i + matched_len] in lex.hour_markers:
                i += matched_len
                continue

            # Check if immediately followed by a unit
            unit = None
            next_idx = i + matched_len
            if next_idx < n:
                cand_unit = words[next_idx]
                if cand_unit in lex.unit_canonical:
                    unit = lex.unit_canonical[cand_unit]
                    matched_len += 1

            if unit == "kg":
                result["weight_kg"] = val
                result["unit"] = "kg"
            elif unit == "gram":
                result["weight_gram"] = int(val)
                result["unit"] = "gram"
            elif unit in ("piece", "plate"):
                result["quantity"] = int(val)
                result["unit"] = unit
            else:
                # Default heuristic based on magnitude and fractional nature
                if val % 1 != 0 or val <= 5.0:
                    # Likely cake weight in kg unless specified
                    result["quantity"] = int(val) if val.is_integer() else None
                    result["weight_kg"] = val
                else:
                    result["quantity"] = int(val)

            i += matched_len
            continue

        i += 1

    return result
