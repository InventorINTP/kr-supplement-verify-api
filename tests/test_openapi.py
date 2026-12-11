from __future__ import annotations

import json
from pathlib import Path

import yaml

from app.main import create_app

ROOT = Path(__file__).resolve().parent.parent


def test_committed_openapi_yaml_is_in_sync_with_app():
    """Regenerate with: python scripts/export_openapi.py"""
    expected = json.loads(json.dumps(create_app().openapi()))
    committed = yaml.safe_load((ROOT / "openapi.yaml").read_text(encoding="utf-8"))
    assert committed == expected


def test_security_scheme_documented():
    spec = create_app().openapi()
    scheme = spec["components"]["securitySchemes"]["RapidAPIProxySecret"]
    assert scheme == {"type": "apiKey", "in": "header", "name": "X-RapidAPI-Proxy-Secret"}
    assert spec["paths"]["/health"]["get"]["security"] == []
    assert set(spec["paths"]) == {"/health", "/v1/kr/supplements/search", "/v1/kr/supplements/{report_no}"}
