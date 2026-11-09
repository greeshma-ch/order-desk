"""backend/app/api/eval.py

API endpoint to serve latest evaluation metrics from eval/results/latest.json.
"""

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter

router = APIRouter()

REPO_ROOT = Path(__file__).resolve().parents[3]
LATEST_EVAL_FILE = REPO_ROOT / "eval" / "results" / "latest.json"


@router.get("/eval/latest")
def get_latest_eval() -> dict[str, Any]:
    """Returns the latest eval results from eval/results/latest.json if available."""
    if LATEST_EVAL_FILE.exists():
        try:
            return json.loads(LATEST_EVAL_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass

    return {
        "status": "pending",
        "message": "No evaluation run recorded yet.",
        "results": [],
    }
