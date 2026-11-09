#!/usr/bin/env python3
"""Run eval harness - entry point for CI."""

import asyncio
import sys
from pathlib import Path

# Add eval to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from eval.config import EvalConfig
from eval.runner import run_eval


async def main():
    """Run evaluation with default config."""
    config = EvalConfig(
        mock_gnani=True,
        max_credits_per_run=100.0,
    )

    # Check for lexicon directory
    lexicon_dir = Path("lexicon")
    if not lexicon_dir.exists():
        print(f"ERROR: Lexicon directory not found at {lexicon_dir}")
        print("Run from repo root where lexicon/ exists")
        return 1

    try:
        print(f"Starting eval run with config:")
        print(f"  Languages: {config.languages}")
        print(f"  SNR levels: {config.snr_levels}")
        print(f"  Voices: {config.voices}")
        print(f"  Orders per config: {config.orders_per_lang_per_config}")
        print(f"  Owner commands per config: {config.owner_commands_per_lang_per_config}")
        print(f"  Max credits: {config.max_credits_per_run}")
        print()

        results = await run_eval(
            config=config,
            lexicon_dir=lexicon_dir,
            split="test",
            mock=True
        )

        print(f"\n✓ Eval complete: {len(results)} results generated")
        print(f"  Output: {config.results_dir / 'latest.json'}")
        return 0

    except Exception as e:
        print(f"\n✗ Eval failed: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))