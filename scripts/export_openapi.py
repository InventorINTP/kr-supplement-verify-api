"""Regenerate openapi.yaml from the FastAPI app.  Usage: python scripts/export_openapi.py"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.main import create_app  # noqa: E402


def main() -> None:
    spec = json.loads(json.dumps(create_app().openapi()))
    out = ROOT / "openapi.yaml"
    out.write_text(yaml.safe_dump(spec, sort_keys=False, allow_unicode=True, width=100), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
