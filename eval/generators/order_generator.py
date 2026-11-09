"""Synthetic order generator from templates."""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from eval.config import EvalConfig, Language


@dataclass(frozen=True)
class OrderTemplate:
    """A single order template with slots."""
    template: str
    slots: dict[str, list[str]]  # slot_name -> possible values
    language: Language
    config_name: str  # e.g., "bakery_delivery", "kitchen_pickup"


@dataclass(frozen=True)
class GeneratedOrder:
    """A generated order with filled slots."""
    text: str
    language: Language
    config_name: str
    filled_slots: dict[str, str]
    template_id: str


class OrderGenerator:
    """Generates synthetic orders from language templates."""

    def __init__(self, config: EvalConfig, lexicon_dir: Path):
        self.config = config
        self.lexicon_dir = lexicon_dir
        self._templates: dict[Language, list[OrderTemplate]] = {}
        self._rng = random.Random(config.random_seed)

    def load_templates(self) -> None:
        """Load templates from lexicon/templates/{lang}.yaml."""
        for lang in self.config.languages:
            template_path = self.lexicon_dir / "templates" / f"{lang}.yaml"
            if not template_path.exists():
                continue

            with open(template_path, encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}

            templates = []
            for config_name, config_data in data.items():
                if not isinstance(config_data, dict):
                    continue
                template_str = config_data.get("template", "")
                slots = config_data.get("slots", {})
                if template_str and slots:
                    templates.append(OrderTemplate(
                        template=template_str,
                        slots=slots,
                        language=lang,
                        config_name=config_name
                    ))
            self._templates[lang] = templates

    def _fill_template(self, template: OrderTemplate) -> GeneratedOrder:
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

        return GeneratedOrder(
            text=text,
            language=template.language,
            config_name=template.config_name,
            filled_slots=filled,
            template_id=f"{template.language}_{template.config_name}"
        )

    def generate(self, count: int | None = None) -> list[GeneratedOrder]:
        """Generate synthetic orders.

        Args:
            count: Total orders to generate. If None, uses config.orders_per_lang_per_config
                   per language per config.
        """
        if not self._templates:
            self.load_templates()

        orders = []
        per_config = count or self.config.orders_per_lang_per_config

        for lang in self.config.languages:
            templates = self._templates.get(lang, [])
            if not templates:
                continue

            for template in templates:
                for _ in range(per_config):
                    orders.append(self._fill_template(template))

        self._rng.shuffle(orders)
        return orders


def load_menu_aliases(lexicon_dir: Path, language: Language) -> dict[str, list[str]]:
    """Load item aliases from lexicon for fuzzy matching reference."""
    # This would load from lexicon/items.yaml or similar
    # For now return empty dict - real implementation loads from backend menu
    return {}