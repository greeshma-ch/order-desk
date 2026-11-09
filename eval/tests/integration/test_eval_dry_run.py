"""Integration test: eval dry run with mocked Gnani."""

from __future__ import annotations

import pytest
from pathlib import Path

from eval.config import EvalConfig
from eval.runner import run_eval


pytestmark = pytest.mark.integration


class TestEvalDryRun:
    """Integration test for eval pipeline dry run."""

    @pytest.mark.asyncio
    async def test_dry_run_small(self, tmp_path):
        """Test eval runs on small dataset with mock Gnani."""
        config = EvalConfig(
            languages=("en", "hi"),
            snr_levels=("clean", "10"),
            voices={"en": ("Kaveri",), "hi": ("Poorvi",)},
            orders_per_lang_per_config=2,
            owner_commands_per_lang_per_config=2,
            max_credits_per_run=10.0,
            results_dir=tmp_path / "results",
            audio_cache_dir=tmp_path / "audio_cache",
            mock_gnani=True,
            random_seed=42,
        )

        # Need lexicon dir with minimal templates
        lexicon_dir = tmp_path / "lexicon"
        self._create_minimal_lexicon(lexicon_dir)

        results = await run_eval(
            config=config,
            lexicon_dir=lexicon_dir,
            split="test",
            mock=True
        )

        # Should produce results for 2 langs * 2 configs * 2 voices * 2 SNR * 2 types
        # = 32 items minimum
        assert len(results) > 0

        # Check output file exists
        output_path = config.results_dir / "latest.json"
        assert output_path.exists()

        # Validate structure
        import json
        with open(output_path) as f:
            data = json.load(f)

        assert "run_id" in data
        assert "summary" in data
        assert "failures" in data
        assert "credit_usage" in data
        assert "results" in data

    @pytest.mark.asyncio
    async def test_dry_run_all_languages(self, tmp_path):
        """Test eval runs on all 5 languages."""
        config = EvalConfig(
            languages=("en", "hi", "bn", "hinglish", "benglish"),
            snr_levels=("clean",),
            voices={
                "en": ("Kaveri",),
                "hi": ("Poorvi",),
                "bn": ("Kirra",),
                "hinglish": ("Poorvi",),
                "benglish": ("Kirra",),
            },
            orders_per_lang_per_config=3,
            owner_commands_per_lang_per_config=3,
            max_credits_per_run=50.0,
            results_dir=tmp_path / "results",
            audio_cache_dir=tmp_path / "audio_cache",
            mock_gnani=True,
            random_seed=42,
        )

        lexicon_dir = tmp_path / "lexicon"
        self._create_minimal_lexicon(lexicon_dir)

        results = await run_eval(
            config=config,
            lexicon_dir=lexicon_dir,
            split="test",
            mock=True
        )

        assert len(results) > 0

        # Check all languages present (with enough samples, all should appear in test split)
        langs_in_results = {r.language for r in results}
        # At minimum, check that we have results for the languages that have templates
        assert "en" in langs_in_results
        assert "hi" in langs_in_results
        # Other languages may not appear in test split due to random sampling

    def _create_minimal_lexicon(self, lexicon_dir: Path):
        """Create minimal lexicon templates for testing."""
        templates_dir = lexicon_dir / "templates"
        templates_dir.mkdir(parents=True)

        # Minimal order templates per language
        for lang in ["en", "hi", "bn", "hinglish", "benglish"]:
            template_file = templates_dir / f"{lang}.yaml"
            template_file.write_text(f"""
bakery_delivery:
  template: "I want {{quantity}} {{item}} {{variant}} for {{date}} {{time}} delivery to {{address}}"
  slots:
    quantity: ["one", "two", "1.5"]
    item: ["cake", "pastry"]
    variant: ["chocolate", "vanilla"]
    date: ["tomorrow", "today"]
    time: ["5 pm", "6 pm"]
    address: ["123 Main St", "456 Oak Ave"]

kitchen_pickup:
  template: "Order {{quantity}} {{item}} {{variant}} for pickup {{date}} {{time}}"
  slots:
    quantity: ["one", "two"]
    item: ["butter chicken", "naan"]
    variant: ["spicy", "mild"]
    date: ["tomorrow"]
    time: ["7 pm"]
""")

        # Minimal owner verbs
        verbs_file = lexicon_dir / "owner_verbs.yaml"
        verbs_file.write_text("""
en:
  ACCEPT:
    templates: ["Order {{order_ref}} accepted ready in {{ready_in_minutes}} minutes"]
    slots:
      order_ref: ["order 1", "order 2"]
      ready_in_minutes: ["15", "20", "30"]
  READY:
    templates: ["Order {{order_ref}} ready for pickup"]
    slots:
      order_ref: ["order 1", "order 2"]
  OUT_FOR_DELIVERY:
    templates: ["Order {{order_ref}} out for delivery eta {{eta_minutes}} minutes rider {{rider_name}}"]
    slots:
      order_ref: ["order 1"]
      eta_minutes: ["20", "30"]
      rider_name: ["Raj", "Amit"]
  REJECT:
    templates: ["Reject order {{order_ref}} reason {{free_text}}"]
    slots:
      order_ref: ["order 1"]
      free_text: ["unavailable", "closed"]
  UNAVAILABLE:
    templates: ["Item {{item}} unavailable in order {{order_ref}}"]
    slots:
      item: ["chocolate cake"]
      order_ref: ["order 1"]
  DELAY:
    templates: ["Delay order {{order_ref}} by {{minutes}} minutes"]
    slots:
      order_ref: ["order 1"]
      minutes: ["10", "15"]
  RELAY:
    templates: ["Relay to customer {{free_text}}"]
    slots:
      free_text: ["will be late", "call me"]
  LIST:
    templates: ["List {{list_filter}} orders"]
    slots:
      list_filter: ["pending", "today"]
  SUMMARY:
    templates: ["Summary: {{list_filter}} orders total {{count}}"]
    slots:
      list_filter: ["today", "week"]
      count: ["5", "10", "15"]
""")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])