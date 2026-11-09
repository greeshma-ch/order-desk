"""CLI entry point for eval harness."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from eval.config import EvalConfig
from eval.runner import run_eval


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Order Desk Evaluation Harness")
    parser.add_argument(
        "--split",
        choices=["dev", "test"],
        default="test",
        help="Which split to evaluate (default: test)"
    )
    parser.add_argument(
        "--languages",
        nargs="+",
        choices=["en", "hi", "bn", "hinglish", "benglish"],
        help="Languages to evaluate (default: all)"
    )
    parser.add_argument(
        "--snr",
        nargs="+",
        choices=["clean", "20", "10", "5"],
        help="SNR levels to test (default: all)"
    )
    parser.add_argument(
        "--orders-per-config",
        type=int,
        default=15,
        help="Orders per language per config (default: 15)"
    )
    parser.add_argument(
        "--owner-commands-per-config",
        type=int,
        default=15,
        help="Owner commands per language per config (default: 15)"
    )
    parser.add_argument(
        "--max-credits",
        type=float,
        default=100.0,
        help="Max credits for this run (default: 100)"
    )
    parser.add_argument(
        "--lexicon-dir",
        type=Path,
        default=Path("lexicon"),
        help="Path to lexicon directory (default: lexicon)"
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=Path("eval/results"),
        help="Output directory for results (default: eval/results)"
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        default=True,
        help="Use mock Gnani (default: True)"
    )
    parser.add_argument(
        "--no-mock",
        action="store_false",
        dest="mock",
        help="Use live Gnani (not implemented)"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed (default: 42)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print credit estimate only, don't run"
    )
    return parser


def config_from_args(args: argparse.Namespace) -> EvalConfig:
    """Build EvalConfig from CLI args."""
    languages = tuple(args.languages) if args.languages else EvalConfig().languages
    snr_levels = tuple(args.snr) if args.snr else EvalConfig().snr_levels
    voices = EvalConfig().voices  # Default voices

    if args.languages:
        voices = {lang: EvalConfig().voices.get(lang, ("Kaveri",)) for lang in args.languages}

    return EvalConfig(
        languages=languages,
        snr_levels=snr_levels,
        voices=voices,
        orders_per_lang_per_config=args.orders_per_config,
        owner_commands_per_lang_per_config=args.owner_commands_per_config,
        max_credits_per_run=args.max_credits,
        random_seed=args.seed,
        lexicon_dir=args.lexicon_dir,
        results_dir=args.results_dir,
        mock_gnani=args.mock,
    )


async def main_async(args: argparse.Namespace) -> int:
    config = config_from_args(args)

    if not config.lexicon_dir.exists():
        print(f"Error: Lexicon directory not found: {config.lexicon_dir}")
        return 1

    if args.dry_run:
        # Functional mock run (no real API calls) - still exercises full pipeline
        from eval.runner import run_eval
        try:
            results = await run_eval(
                config=config,
                lexicon_dir=config.lexicon_dir,
                split=args.split,
                mock=True
            )
            print(f"\nFunctional mock complete: {len(results)} results")
            return 0
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1

    # Validate lexicon directory
    if not config.lexicon_dir.exists():
        print(f"Error: Lexicon directory not found: {config.lexicon_dir}")
        return 1

    try:
        results = await run_eval(
            config=config,
            lexicon_dir=config.lexicon_dir,
            split=args.split,
            mock=args.mock
        )
        print(f"\nEval complete: {len(results)} results")
        return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    sys.exit(main())