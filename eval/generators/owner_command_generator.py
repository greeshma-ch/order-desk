"""Synthetic owner command generator from owner_verbs.yaml."""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from eval.config import EvalConfig, Language


@dataclass(frozen=True)
class OwnerCommandTemplate:
    """A single owner command template with slots."""
    template: str
    slots: dict[str, list[str]]
    language: Language
    intent: str
    config_name: str


@dataclass(frozen=True)
class GeneratedOwnerCommand:
    """A generated owner command with filled slots."""
    text: str
    language: Language
    intent: str
    config_name: str
    filled_slots: dict[str, str]
    template_id: str


class OwnerCommandGenerator:
    """Generates synthetic owner commands from lexicon/owner_verbs.yaml."""

    INTENTS = (
        "ACCEPT", "REJECT", "UNAVAILABLE", "READY", "OUT_FOR_DELIVERY",
        "READY_AND_DISPATCH", "DELAY", "RELAY", "LIST", "SUMMARY"
    )

    def __init__(self, config: EvalConfig, lexicon_dir: Path):
        self.config = config
        self.lexicon_dir = lexicon_dir
        self._templates: dict[Language, list[OwnerCommandTemplate]] = {}
        self._rng = random.Random(config.random_seed + 1)  # Different seed

    def load_templates(self) -> None:
        """Load templates from lexicon/owner_verbs.yaml."""
        verbs_path = self.lexicon_dir / "owner_verbs.yaml"
        if not verbs_path.exists():
            return

        with open(verbs_path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        for lang in self.config.languages:
            lang_data = data.get(lang, {})
            if not isinstance(lang_data, dict):
                continue

            templates = []
            for intent, intent_data in lang_data.items():
                if intent not in self.INTENTS:
                    continue
                if not isinstance(intent_data, dict):
                    continue

                # Handle both list of templates and single template
                template_list = intent_data.get("templates", [])
                if isinstance(template_list, str):
                    template_list = [template_list]
                elif not isinstance(template_list, list):
                    template_list = []

                slots = intent_data.get("slots", {})

                for tmpl in template_list:
                    if not tmpl:
                        continue
                    templates.append(OwnerCommandTemplate(
                        template=tmpl,
                        slots=slots,
                        language=lang,
                        intent=intent,
                        config_name=f"{intent.lower()}"
                    ))
            self._templates[lang] = templates

    def _fill_template(self, template: OwnerCommandTemplate) -> GeneratedOwnerCommand:
        """Fill a single template with random slot values."""
        filled = {}
        text = template.template

        for slot_name, values in template.slots.items():
            if not values:
                filled[slot_name] = ""
                continue
            value = self._rng.choice(values)
            filled[slot_name] = value
            text = text.replace(f"{{{slot_name}}}", value)

        return GeneratedOwnerCommand(
            text=text,
            language=template.language,
            intent=template.intent,
            config_name=template.config_name,
            filled_slots=filled,
            template_id=f"{template.language}_{template.intent}"
        )

    def generate(self, count: int | None = None) -> list[GeneratedOwnerCommand]:
        """Generate synthetic owner commands.

        Args:
            count: Total commands to generate per language per intent.
                   If None, uses config.owner_commands_per_lang_per_config.
        """
        if not self._templates:
            self.load_templates()

        commands = []
        per_config = count or self.config.owner_commands_per_lang_per_config

        for lang in self.config.languages:
            templates = self._templates.get(lang, [])
            if not templates:
                continue

            for template in templates:
                for _ in range(per_config):
                    commands.append(self._fill_template(template))

        self._rng.shuffle(commands)
        return commands