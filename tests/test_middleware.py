from __future__ import annotations

from app.config import get_settings

from .conftest import SAMPLE_ITEM, SECRET, json_response, ok_payload


def handler(_request):
    return json_response(ok_payload([SAMPLE_ITEM]))


SEARCH = "/v1/kr/supplements/search?product_name=vit"


def test_health_is_public(make_client):
    client = make_client(handler, headers={})
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_docs_and_openapi_are_public(make_client):
    client = make_client(handler, headers={})
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/docs").status_code == 200


def test_missing_header_is_rejected(make_client):
    client = make_client(handler, headers={})
    r = client.get(SEARCH)
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "invalid_gateway_secret"


def test_wrong_header_is_rejected(make_client):
    client = make_client(handler, headers={"X-RapidAPI-Proxy-Secret": "nope"})
    assert client.get(SEARCH).status_code == 401


def test_prefix_of_secret_is_rejected(make_client):
    client = make_client(handler, headers={"X-RapidAPI-Proxy-Secret": SECRET[:-1]})
    assert client.get(SEARCH).status_code == 401


def test_correct_header_passes(make_client):
    client = make_client(handler)
    assert client.get(SEARCH).status_code == 200


def test_fails_closed_when_secret_not_configured(make_client, monkeypatch):
    monkeypatch.delenv("RAPIDAPI_PROXY_SECRET")
    get_settings.cache_clear()
    client = make_client(handler, headers={})
    r = client.get(SEARCH)
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "gateway_secret_not_configured"


def test_explicit_local_dev_opt_out(make_client, monkeypatch):
    monkeypatch.delenv("RAPIDAPI_PROXY_SECRET")
    monkeypatch.setenv("REQUIRE_PROXY_SECRET", "false")
    get_settings.cache_clear()
    client = make_client(handler, headers={})
    assert client.get(SEARCH).status_code == 200


def test_secret_never_echoed_in_error(make_client):
    client = make_client(handler, headers={"X-RapidAPI-Proxy-Secret": "wrong"})
    assert SECRET not in client.get(SEARCH).text
