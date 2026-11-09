"""Audio cache for eval - file-based with size cap."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


@dataclass
class CacheEntry:
    """Single cache entry metadata."""
    key: str
    filename: str
    size: int
    created_at: float
    last_used: float
    metadata: dict[str, Any]


class AudioCache:
    """File-based audio cache with LRU eviction and size cap."""

    def __init__(self, cache_dir: Path, max_size_mb: int = 500):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.index_path = self.cache_dir / "index.json"
        self._index: dict[str, CacheEntry] = {}
        self._load_index()

    def _load_index(self) -> None:
        if self.index_path.exists():
            with open(self.index_path, encoding="utf-8") as f:
                data = json.load(f)
                self._index = {k: CacheEntry(**v) for k, v in data.items()}

    def _save_index(self) -> None:
        data = {k: asdict(v) for k, v in self._index.items()}
        with open(self.index_path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def _current_size(self) -> int:
        return sum(e.size for e in self._index.values())

    def _evict_if_needed(self) -> None:
        """Evict LRU entries until under size cap."""
        while self._current_size() > self.max_size_bytes and self._index:
            # Find LRU entry
            lru_key = min(self._index.keys(), key=lambda k: self._index[k].last_used)
            entry = self._index.pop(lru_key)
            (self.cache_dir / entry.filename).unlink(missing_ok=True)
        self._save_index()

    def _make_key(self, *components: str) -> str:
        """Create cache key from components."""
        data = "|".join(components)
        return hashlib.sha256(data.encode()).hexdigest()[:32]

    def _safe_filename(self, key: str) -> str:
        """Convert key to safe filename using hash."""
        return f"{hashlib.sha256(key.encode()).hexdigest()[:32]}.wav"

    def get(self, key: str) -> bytes | None:
        """Get cached audio by key."""
        entry = self._index.get(key)
        if not entry:
            return None

        path = self.cache_dir / entry.filename
        if not path.exists():
            self._index.pop(key, None)
            self._save_index()
            return None

        # Update last_used
        entry.last_used = time.time()
        self._save_index()
        return path.read_bytes()

    def set(self, key: str, audio_bytes: bytes, metadata: dict[str, Any] | None = None) -> None:
        """Store audio in cache."""
        self._evict_if_needed()

        filename = self._safe_filename(key)
        path = self.cache_dir / filename
        path.write_bytes(audio_bytes)

        entry = CacheEntry(
            key=key,
            filename=filename,
            size=len(audio_bytes),
            created_at=time.time(),
            last_used=time.time(),
            metadata=metadata or {}
        )
        self._index[key] = entry
        self._save_index()

    def has(self, key: str) -> bool:
        """Check if key exists in cache."""
        entry = self._index.get(key)
        if not entry:
            return False
        return (self.cache_dir / entry.filename).exists()

    def clear(self) -> None:
        """Clear all cached audio."""
        for entry in self._index.values():
            (self.cache_dir / entry.filename).unlink(missing_ok=True)
        self._index.clear()
        self._save_index()

    def stats(self) -> dict[str, Any]:
        """Get cache statistics."""
        return {
            "entries": len(self._index),
            "total_size_mb": self._current_size() / (1024 * 1024),
            "max_size_mb": self.max_size_mb,
        }

    @property
    def max_size_mb(self) -> int:
        return self.max_size_bytes // (1024 * 1024)