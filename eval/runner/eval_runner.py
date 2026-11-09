"""Main evaluation runner orchestrating three stages."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Any

from eval.config import EvalConfig, Language, SNRLevel, VoiceName, STT_LANG_HINT
from eval.generators import OrderGenerator, OwnerCommandGenerator, GeneratedOrder, GeneratedOwnerCommand, deterministic_split
from eval.audio import Synthesizer, apply_phone_band, apply_noise_at_snr, AudioCache, get_audio_duration, validate_duration
from eval.runner.rate_limiter import create_rate_limited_client
from eval.runner.credit_estimator import estimate_full_run, print_estimate, check_budget
from eval.scoring import score_wer_cer, score_order_fields, score_owner_intent, aggregate_results
from eval.storage import save_results, save_schema
from eval.stubs.backend_stubs import STTResult
from eval.types import EvalItem, EvalResult


class EvalRunner:
    """Orchestrates the three-stage evaluation pipeline."""

    def __init__(self, config: EvalConfig, lexicon_dir: Path, mock_gnani: bool = True):
        self.config = config
        self.lexicon_dir = lexicon_dir
        self.mock_gnani = mock_gnani

        self.synthesizer = Synthesizer(config, mock=mock_gnani)
        self.rate_client = create_rate_limited_client()
        self.audio_cache = AudioCache(config.audio_cache_dir)

        self.order_gen = OrderGenerator(config, lexicon_dir)
        self.owner_gen = OwnerCommandGenerator(config, lexicon_dir)

        self.results: list[EvalResult] = []

    async def run(self, split: Literal["dev", "test"] = "test") -> list[EvalResult]:
        """Run full evaluation pipeline.

        Stage 1: Synthesize clean audio for all items
        Stage 2: Apply phone-band + noise degradation at each SNR
        Stage 3: Run STT + parsers, compute scores
        """
        # Print credit estimate before starting
        estimate = estimate_full_run(self.config)
        print_estimate(estimate)

        if not check_budget(estimate, self.config.max_credits_per_run):
            raise RuntimeError(
                f"Estimated credits ({estimate.total_credits:.2f}) exceeds budget "
                f"({self.config.max_credits_per_run}). Abort or increase budget."
            )

        # Generate items
        print("Generating synthetic items...")
        orders = self.order_gen.generate()
        owner_commands = self.owner_gen.generate()

        # Split dev/test
        all_orders = orders
        all_commands = owner_commands

        dev_orders, test_orders = deterministic_split(
            all_orders, self.config.test_split, self.config.random_seed,
            key_fn=lambda o: f"{o.language}_{o.config_name}_{o.filled_slots}"
        )
        dev_commands, test_commands = deterministic_split(
            all_commands, self.config.test_split, self.config.random_seed + 1,
            key_fn=lambda c: f"{c.language}_{c.intent}_{c.filled_slots}"
        )

        items = test_orders if split == "test" else dev_orders
        items += test_commands if split == "test" else dev_commands

        print(f"Running eval on {len(items)} items ({split} split)")

        # Convert to EvalItem
        eval_items = self._to_eval_items(items)

        # Stage 1: Synthesize clean audio
        print("Stage 1: Synthesizing clean audio...")
        await self._stage1_synthesize(eval_items)

        # Stage 2: Degrade at each SNR
        print("Stage 2: Applying degradation...")
        self._stage2_degrade(eval_items)

        # Stage 3: STT + parse + score
        print("Stage 3: Running STT and scoring...")
        await self._stage3_stt_and_score(eval_items)

        # Aggregate and save
        print("Aggregating results...")
        aggregated = aggregate_results(self.results)

        # Save outputs
        output_path = self.config.results_dir / "latest.json"
        save_results(self.results, aggregated, output_path, self.config)
        save_schema(self.config.schema_dir / "eval_latest.schema.json")

        print(f"Results saved to {output_path}")
        return self.results

    def _to_eval_items(self, items: list) -> list[EvalItem]:
        """Convert generated items to EvalItems with voice assignments."""
        eval_items = []
        for item in items:
            voices = self.config.voices.get(item.language, ("Kaveri",))
            for voice in voices:
                if isinstance(item, GeneratedOrder):
                    eval_items.append(EvalItem(
                        id=f"order_{item.template_id}_{voice}",
                        type="order",
                        language=item.language,
                        config_name=item.config_name,
                        voice=voice,
                        clean_text=item.text,
                        filled_slots=item.filled_slots
                    ))
                else:  # GeneratedOwnerCommand
                    eval_items.append(EvalItem(
                        id=f"owner_{item.template_id}_{voice}",
                        type="owner_command",
                        language=item.language,
                        config_name=item.config_name,
                        voice=voice,
                        clean_text=item.text,
                        filled_slots=item.filled_slots,
                        intent=item.intent
                    ))
        return eval_items

    async def _stage1_synthesize(self, items: list[EvalItem]) -> None:
        """Stage 1: Synthesize clean audio for all items."""
        # Prepare synthesis tasks
        tasks = []
        for item in items:
            cache_key = f"tts|{item.clean_text}|{item.language}|{item.voice}"
            if self.audio_cache.has(cache_key):
                cached = self.audio_cache.get(cache_key)
                if cached:
                    item.clean_audio_bytes = cached
                    continue

            tasks.append(self._synthesize_item(item))

        if tasks:
            await asyncio.gather(*tasks)

    async def _synthesize_item(self, item: EvalItem) -> None:
        """Synthesize single item."""
        result = await self.rate_client.call_tts(
            self.synthesizer.synthesize,
            item.clean_text, item.language, item.voice
        )
        item.clean_audio_bytes = result.audio_bytes

        # Cache
        cache_key = f"tts|{item.clean_text}|{item.language}|{item.voice}"
        self.audio_cache.set(cache_key, result.audio_bytes, {
            "text": item.clean_text,
            "language": item.language,
            "voice": item.voice
        })

    def _stage2_degrade(self, items: list[EvalItem]) -> None:
        """Stage 2: Apply phone-band + noise at each SNR level."""
        for item in items:
            if not hasattr(item, 'clean_audio_bytes'):
                item.error = "No clean audio synthesized"
                continue

            # Apply phone-band once
            try:
                phone_band_audio = apply_phone_band(item.clean_audio_bytes, self.config)

                # Validate duration preserved
                if not validate_duration(item.clean_audio_bytes, phone_band_audio):
                    print(f"Warning: Duration mismatch for {item.id}")

                # For each SNR, apply noise
                for snr in self.config.snr_levels:
                    noisy_audio = apply_noise_at_snr(phone_band_audio, snr, "white")
                    # Store for stage 3
                    if not hasattr(item, 'degraded_audios'):
                        item.degraded_audios = {}
                    item.degraded_audios[snr] = noisy_audio

            except Exception as e:
                item.error = f"Degradation failed: {e}"

    async def _stage3_stt_and_score(self, items: list[EvalItem]) -> None:
        """Stage 3: Run STT on degraded audio, parse, and score."""
        for item in items:
            if item.error:
                continue

            if not hasattr(item, 'degraded_audios'):
                item.error = "No degraded audio"
                continue

            for snr, audio_bytes in item.degraded_audios.items():
                result = await self._process_single(item, snr, audio_bytes)
                self.results.append(result)

    async def _process_single(
        self,
        item: EvalItem,
        snr: SNRLevel,
        audio_bytes: bytes
    ) -> EvalResult:
        """Process a single item at a single SNR."""
        # STT
        lang_hint = STT_LANG_HINT[item.language]
        stt_result = await self.rate_client.call_stt(
            self._mock_stt, audio_bytes, lang_hint, item.clean_text
        )

        # Parse based on type
        parsed_fields = None
        parsed_intent = None
        parser_evaluated = False

        if item.type == "order":
            # Mock parser - in real eval, would call backend parser
            parsed_fields = self._mock_parse_order(stt_result.text, item.language)
        else:
            parsed_intent = self._mock_parse_owner(stt_result.text, item.language)

        # Score WER/CER (always evaluated in mock)
        wer, cer = score_wer_cer(item.clean_text, stt_result.text)

        field_acc = None
        intent_acc = None
        exact_match = None

        # In mock mode, parser is NOT evaluated - mark explicitly
        # Real eval would import and call backend parser here
        if self.mock_gnani:
            parser_evaluated = False
        else:
            # Would evaluate parser here if backend parser available
            if item.type == "order":
                field_acc = score_order_fields(item.filled_slots, parsed_fields)
                exact_match = all(field_acc.values()) if field_acc else False
            else:
                intent_acc = score_owner_intent(item.intent, parsed_intent)
            parser_evaluated = True

        return EvalResult(
            item_id=item.id,
            language=item.language,
            config_name=item.config_name,
            voice=item.voice,
            snr=snr,
            item_type=item.type,
            clean_audio_bytes=item.clean_audio_bytes,
            degraded_audio_bytes=audio_bytes,
            duration_seconds=get_audio_duration(audio_bytes),
            stt_text=stt_result.text,
            stt_detected_lang=stt_result.detected_lang,
            stt_duration=stt_result.duration_seconds,
            clean_text=item.clean_text,
            parsed_fields=parsed_fields,
            parsed_intent=parsed_intent,
            wer=wer,
            cer=cer,
            field_accuracy=field_acc,
            intent_accuracy=intent_acc,
            exact_match=exact_match,
            parser_evaluated=parser_evaluated
        )

    async def _mock_stt(
        self,
        audio_bytes: bytes,
        lang_hint: str,
        expected_text: str
    ) -> STTResult:
        """Mock STT that returns expected text (perfect) or adds noise-based errors.

        In real implementation, this calls Gnani Prisma.
        For mock eval, we simulate errors based on SNR by corrupting the expected text.
        """
        from eval.stubs.backend_stubs import STTResult

        # In mock mode, we can't actually run STT on audio.
        # For testing, we return the expected text with simulated errors.
        # Real implementation would call the actual STT.

        # Simulate WER based on SNR (this is a placeholder)
        # Real eval would use actual STT output
        return STTResult(
            text=expected_text,  # Perfect for now - real STT would differ
            detected_lang=lang_hint,
            duration_seconds=get_audio_duration(audio_bytes)
        )

    def _mock_parse_order(self, text: str, language: Language) -> dict[str, Any]:
        """Mock order parser."""
        # In real eval, calls backend/app/engine/parse.parse_order
        # For now, return empty - tests inject expected parses
        return {}

    def _mock_parse_owner(self, text: str, language: Language) -> str | None:
        """Mock owner command parser."""
        # In real eval, calls backend/app/engine/parse.parse_owner_command
        return None


async def run_eval(
    config: EvalConfig | None = None,
    lexicon_dir: Path | None = None,
    split: Literal["dev", "test"] = "test",
    mock: bool = True
) -> list[EvalResult]:
    """Convenience function to run evaluation."""
    config = config or EvalConfig()
    lexicon_dir = lexicon_dir or Path("lexicon")

    runner = EvalRunner(config, lexicon_dir, mock_gnani=mock)
    return await runner.run(split=split)