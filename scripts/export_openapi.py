#!/usr/bin/env python3
"""scripts/export_openapi.py

Exports the current OpenAPI JSON specification from FastAPI app into docs/openapi.json.
Owned by Track A (Backend).
"""

import json
from pathlib import Path
import sys

# Add project root to sys.path
root_dir = Path(__file__).resolve().parents[1]
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from backend.app.main import app

out_path = root_dir / "docs" / "openapi.json"
out_path.parent.mkdir(parents=True, exist_ok=True)

schema = app.openapi()
out_path.write_text(json.dumps(schema, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Exported OpenAPI spec ({len(json.dumps(schema))} bytes) to {out_path}")

