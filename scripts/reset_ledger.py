#!/usr/bin/env python3
"""scripts/reset_ledger.py

Utility to clear or reset the Gnani credit usage ledger (`gnani_usage`) and optional audio cache.
Useful after running test spikes, evaluation dry-runs, or when resetting the development database.

Usage:
    python scripts/reset_ledger.py [--source SOURCE] [--cache] [--yes]
"""

import argparse
import sys
from pathlib import Path

# Ensure UTF-8 output on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

root_dir = Path(__file__).resolve().parents[1]
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.db.models import AudioCache, GnaniUsage
from backend.app.db.session import SessionLocal
from backend.app.gnani.ledger import get_credit_summary


def reset_ledger(
    db: Session,
    source: str | None = None,
    clear_cache: bool = False,
) -> dict[str, int]:
    """Resets ledger rows (optionally filtered by source) and optionally clears audio cache.

    Returns a dict with count of deleted rows.
    """
    # Delete usage rows
    usage_query = delete(GnaniUsage)
    if source:
        usage_query = usage_query.where(GnaniUsage.source == source)
    usage_res = db.execute(usage_query)
    deleted_usage = usage_res.rowcount

    deleted_cache = 0
    if clear_cache:
        cache_res = db.execute(delete(AudioCache))
        deleted_cache = cache_res.rowcount

    db.commit()
    return {
        "deleted_usage": deleted_usage,
        "deleted_cache": deleted_cache,
    }


def main():
    parser = argparse.ArgumentParser(description="Reset Gnani usage ledger")
    parser.add_argument(
        "--source",
        type=str,
        default=None,
        help="Reset only usage rows with this source (e.g., 'spike', 'mock', 'live_test')",
    )
    parser.add_argument(
        "--cache",
        action="store_true",
        help="Also purge all cached audio entries from audio_cache",
    )
    parser.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="Execute immediately without confirmation prompt",
    )
    args = parser.parse_args()

    settings = get_settings()
    db = SessionLocal()
    try:
        before = get_credit_summary(db, settings)
        print("Current Ledger State:")
        print(f"  Total spent: {before['total_spent']} credits")
        print(f"  Remaining:   {before['remaining']} credits")
        print(f"  By source:   {before['spent_by_source']}")

        if not args.yes:
            target = f"source='{args.source}'" if args.source else "ALL usage rows"
            extra = " and audio cache" if args.cache else ""
            ans = (
                input(f"\nAre you sure you want to delete {target}{extra}? [y/N]: ")
                .strip()
                .lower()
            )
            if ans not in ("y", "yes"):
                print("Aborted. No changes made.")
                return

        counts = reset_ledger(db, source=args.source, clear_cache=args.cache)
        after = get_credit_summary(db, settings)

        print("\nReset Complete:")
        print(f"  Deleted {counts['deleted_usage']} usage row(s).")
        if args.cache:
            print(f"  Deleted {counts['deleted_cache']} cached audio entry/entries.")
        print("Updated Ledger State:")
        print(f"  Total spent: {after['total_spent']} credits")
        print(f"  Remaining:   {after['remaining']} credits")
        print(f"  By source:   {after['spent_by_source']}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
