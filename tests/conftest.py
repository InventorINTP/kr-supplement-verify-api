from __future__ import annotations

import asyncio
from typing import Callable

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app, get_http_client

SECRET = "test-gateway-secret"
SERVICE_KEY = "test-service-key-DO-NOT-LEAK"
AUTH = {"X-RapidAPI-Proxy-Secret": SECRET}

# Synthetic records. Field names are the ones the live upstream actually returns (verified
# 2026-12-12): the detail operation returns all eleven, the list operation only the first four.
SAMPLE_ITEM = {
    "STTEMNT_NO": "201900001234",
    "PRDUCT": " 테스트 비타민C",
    "ENTRPS": "테스트제약(주)",
    "REGIST_DT": "20190101",
    "SUNGSANG": "황색의 정제",
    "SRV_USE": "1일 1회, 1회 2정 섭취",
    "INTAKE_HINT1": "특이체질은 성분을 확인 후 섭취",
    "MAIN_FNCTN": "항산화에 필요",
    "BASE_STANDARD": "비타민C: 표시량의 80~150%",
    "DISTB_PD": "제조일로부터 24개월",
    "PRSRV_PD": "직사광선을 피해 보관",
}

# What the list operation returns for the same product.
SAMPLE_LIST_ITEM = {
    "STTEMNT_NO": "201900001234",
    "PRDUCT": " 테스트 비타민C",
    "ENTRPS": "테스트제약(주)",
    "REGIST_DT": "20190101",
}


def ok_payload(items: list[dict], total: int | None = None) -> dict:
    return {
        "header": {"resultCode": "00", "resultMsg": "NORMAL SERVICE."},
        "body": {
            "pageNo": 1,
            "totalCount": len(items) if total is None else total,
            "numOfRows": 10,
            "items": [{"item": i} for i in items],
        },
    }


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("DATA_GO_KR_SERVICE_KEY", SERVICE_KEY)
    monkeypatch.setenv("RAPIDAPI_PROXY_SECRET", SECRET)
    monkeypatch.delenv("REQUIRE_PROXY_SECRET", raising=False)
    monkeypatch.delenv("HTFS_DETAIL_OPERATION", raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def make_client() -> Callable[..., TestClient]:
    """Build a TestClient whose upstream calls are served by `handler` (no network)."""
    opened: list[httpx.AsyncClient] = []

    def _make(handler: Callable[[httpx.Request], httpx.Response], headers: dict | None = None) -> TestClient:
        http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        opened.append(http)
        app = create_app()
        app.dependency_overrides[get_http_client] = lambda: http
        return TestClient(app, headers=AUTH if headers is None else headers)

    yield _make
    for http in opened:
        asyncio.run(http.aclose())


def json_response(payload: dict, status: int = 200) -> httpx.Response:
    return httpx.Response(status, json=payload)
