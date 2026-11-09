"""backend/app/engine/lexicon_loader.py

Loads, validates, and caches lexicon files from the lexicon/ root directory.
"""

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
LEXICON_DIR = REPO_ROOT / "lexicon"


class Lexicon:
    """In-memory loaded lexicon mappings."""

    def __init__(self, data_dir: Path | None = None):
        self.data_dir = data_dir or LEXICON_DIR
        self.numbers: dict[str, int] = {}
        self.fractions_standalone: dict[str, float] = {}
        self.fraction_prefixes: dict[str, dict[str, Any]] = {}
        self.units: dict[str, list[str]] = {}
        self.unit_canonical: dict[str, str] = {}
        self.days: dict[str, dict[str, Any]] = {}
        self.periods: dict[str, dict[str, Any]] = {}
        self.hour_markers: list[str] = []
        self.durations: dict[str, list[str]] = {}
        self.modifiers: dict[str, list[str]] = {}
        self.owner_verbs: dict[str, list[str]] = {}
        self.templates: dict[str, dict[str, str]] = {}

        self.reload()

    def reload(self) -> None:
        # 1. Numbers
        num_file = self.data_dir / "numbers.yaml"
        if num_file.exists():
            data = yaml.safe_load(num_file.read_text(encoding="utf-8")) or {}
            self.numbers = {str(k).lower(): int(v) for k, v in data.get("numbers", {}).items()}

        # 2. Fractions
        frac_file = self.data_dir / "fractions.yaml"
        if frac_file.exists():
            data = yaml.safe_load(frac_file.read_text(encoding="utf-8")) or {}
            self.fractions_standalone = {
                str(k).lower(): float(v) for k, v in data.get("standalone_fractions", {}).items()
            }
            self.fraction_prefixes = {
                str(k).lower(): v for k, v in data.get("prefix_modifiers", {}).items()
            }

        # 3. Units
        units_file = self.data_dir / "units.yaml"
        if units_file.exists():
            data = yaml.safe_load(units_file.read_text(encoding="utf-8")) or {}
            for u_key, u_val in data.get("units", {}).items():
                canonical = u_val.get("canonical", u_key)
                aliases = [a.lower() for a in u_val.get("aliases", [])]
                self.units[canonical] = aliases
                for a in aliases:
                    self.unit_canonical[a] = canonical

        # 4. Time words
        time_file = self.data_dir / "time_words.yaml"
        if time_file.exists():
            data = yaml.safe_load(time_file.read_text(encoding="utf-8")) or {}
            self.days = data.get("days", {})
            self.periods = data.get("periods", {})
            self.hour_markers = [m.lower() for m in data.get("hour_markers", [])]
            for dur_k, dur_v in data.get("durations", {}).items():
                self.durations[dur_k] = [a.lower() for a in dur_v.get("aliases", [])]

        # 5. Modifiers
        mod_file = self.data_dir / "modifiers.yaml"
        if mod_file.exists():
            data = yaml.safe_load(mod_file.read_text(encoding="utf-8")) or {}
            for mod_k, mod_v in data.get("modifiers", {}).items():
                canonical = mod_v.get("canonical", mod_k)
                aliases = [a.lower() for a in mod_v.get("aliases", [])]
                self.modifiers[canonical] = aliases

        # 6. Owner verbs
        verb_file = self.data_dir / "owner_verbs.yaml"
        if verb_file.exists():
            data = yaml.safe_load(verb_file.read_text(encoding="utf-8")) or {}
            self.owner_verbs = {
                k: [v.lower() for v in vals] for k, vals in data.get("verbs", {}).items()
            }

        # 7. Templates
        tpl_dir = self.data_dir / "templates"
        if tpl_dir.exists():
            for tpl_path in tpl_dir.glob("*.yaml"):
                lang = tpl_path.stem.lower()
                tpl_data = yaml.safe_load(tpl_path.read_text(encoding="utf-8")) or {}
                self.templates[lang] = tpl_data.get("templates", {})


@lru_cache
def get_lexicon() -> Lexicon:
    return Lexicon()


def load_lexicon(kind: str, lang: str = "hinglish") -> dict[str, Any]:
    """Helper to retrieve lexicon mapping for kind and language."""
    lex = get_lexicon()
    if kind == "templates":
        return {"templates": lex.templates.get(lang.lower(), {})}
    return {}
