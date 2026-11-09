#!/usr/bin/env python3
"""Print credit estimate for eval run."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from eval.config import EvalConfig
from eval.runner.credit_estimator import estimate_full_run, print_estimate


def main():
    config = EvalConfig()
    estimate = estimate_full_run(config)
    print_estimate(estimate)

    if estimate.total_credits > config.max_credits_per_run:
        print(f"WARNING: Estimate ({estimate.total_credits:.2f}) exceeds "
              f"configured max ({config.max_credits_per_run})")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())