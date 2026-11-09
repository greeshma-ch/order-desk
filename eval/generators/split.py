"""Dev/test split utilities - never tune on test."""

from __future__ import annotations

import hashlib
from typing import TypeVar

T = TypeVar("T")


def deterministic_split(
    items: list[T],
    test_fraction: float,
    seed: int = 42,
    key_fn: callable | None = None
) -> tuple[list[T], list[T]]:
    """Split items deterministically by hash.

    Uses hash of item (or key_fn(item)) to ensure consistent splits
    across runs. Never tune on test set.

    Args:
        items: List of items to split
        test_fraction: Fraction for test set (0.0-1.0)
        seed: Random seed for hash salt
        key_fn: Optional function to extract split key from item

    Returns:
        (dev_items, test_items)
    """
    if not 0 <= test_fraction <= 1:
        raise ValueError("test_fraction must be between 0 and 1")

    dev = []
    test = []
    salt = str(seed).encode()

    for item in items:
        key = key_fn(item) if key_fn else str(item)
        h = hashlib.sha256(salt + key.encode()).hexdigest()
        # Use first 8 hex chars as 0-1 float
        val = int(h[:8], 16) / 0xFFFFFFFF
        if val < test_fraction:
            test.append(item)
        else:
            dev.append(item)

    return dev, test


def split_by_language(
    items: list[T],
    test_fraction: float,
    seed: int = 42,
    lang_fn: callable | None = None
) -> dict[str, tuple[list[T], list[T]]]:
    """Split items per language to ensure balanced representation."""
    from collections import defaultdict

    by_lang: dict[str, list[T]] = defaultdict(list)
    for item in items:
        lang = lang_fn(item) if lang_fn else "unknown"
        by_lang[lang].append(item)

    result = {}
    for lang, lang_items in by_lang.items():
        result[lang] = deterministic_split(lang_items, test_fraction, seed)

    return result