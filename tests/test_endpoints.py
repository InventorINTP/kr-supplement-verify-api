from __future__ import annotations

import httpx

from app.config import get_settings

from .conftest import SAMPLE_ITEM, SAMPLE_LIST_ITEM, SERVICE_KEY, json_response, ok_payload

BASE = "/v1/kr/supplements"


def test_search_uses_the_list_operation_and_sends_correct_upstream_params(make_client):
    """Search must hit getHtfsList01. getHtfsItem01 ignores Prduct/Entrps upstream and would
    return all 46,807 records instead of matches (confirmed against the live service)."""
    seen: list[httpx.Request] = []

    def handler(request):
        seen.append(request)
        return json_response(ok_payload([SAMPLE_LIST_ITEM], total=37))

    client = make_client(handler)
    r = client.get(f"{BASE}/search", params={"product_name": "비타민", "company_name": "테스트", "page": 2, "page_size": 5})
    assert r.status_code == 200
    body = r.json()
    assert body["total_count"] == 37 and body["page"] == 2 and body["page_size"] == 5
    assert body["items"][0]["report_no"] == "201900001234"
    assert body["items"][0]["product_name"] == "테스트 비타민C"
    assert body["items"][0]["company_name"] == "테스트제약(주)"
    # List rows carry no detail fields.
    assert body["items"][0]["functionality"] is None

    assert len(seen) == 1
    req = seen[0]
    assert req.url.path == "/1471000/HtfsInfoService03/getHtfsList01"
    p = req.url.params
    assert p["Prduct"] == "비타민" and p["Entrps"] == "테스트"
    assert p["pageNo"] == "2" and p["numOfRows"] == "5" and p["type"] == "json"
    assert p["ServiceKey"] == SERVICE_KEY


def test_search_detail_true_enriches_each_row(make_client):
    seen: list[httpx.Request] = []

    def handler(request):
        seen.append(request)
        if request.url.path.endswith("/getHtfsList01"):
            return json_response(ok_payload([SAMPLE_LIST_ITEM]))
        assert request.url.path.endswith("/getHtfsItem01")
        assert request.url.params["STTEMNT_NO"] == "201900001234"
        return json_response(ok_payload([SAMPLE_ITEM]))

    client = make_client(handler)
    items = client.get(f"{BASE}/search", params={"product_name": "비타민", "detail": "true"}).json()["items"]
    assert items[0]["functionality"] == "항산화에 필요"
    assert items[0]["standards_and_specifications"] == "비타민C: 표시량의 80~150%"
    assert any(s.url.path.endswith("/getHtfsItem01") for s in seen)


def test_search_detail_true_falls_back_to_list_row_when_detail_fails(make_client):
    def handler(request):
        if request.url.path.endswith("/getHtfsList01"):
            return json_response(ok_payload([SAMPLE_LIST_ITEM]))
        return json_response({"header": {"resultCode": "99", "resultMsg": "boom"}, "body": {}})

    client = make_client(handler)
    r = client.get(f"{BASE}/search", params={"product_name": "비타민", "detail": "true"})
    assert r.status_code == 200
    assert r.json()["items"][0]["product_name"] == "테스트 비타민C"
    assert r.json()["items"][0]["functionality"] is None


def test_search_detail_true_limits_page_size(make_client):
    client = make_client(lambda r: json_response(ok_payload([])))
    r = client.get(f"{BASE}/search", params={"product_name": "x", "detail": "true", "page_size": 50})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "detail_page_size_too_large"
    assert client.get(f"{BASE}/search", params={"product_name": "x", "detail": "true", "page_size": 20}).status_code == 200


def test_search_requires_a_filter(make_client):
    client = make_client(lambda r: json_response(ok_payload([])))
    r = client.get(f"{BASE}/search")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "missing_filter"
    assert client.get(f"{BASE}/search", params={"product_name": "   "}).status_code == 422


def test_search_validates_paging(make_client):
    client = make_client(lambda r: json_response(ok_payload([])))
    assert client.get(f"{BASE}/search", params={"product_name": "x", "page_size": 101}).status_code == 422
    assert client.get(f"{BASE}/search", params={"product_name": "x", "page": 0}).status_code == 422


def test_search_with_no_results(make_client):
    client = make_client(lambda r: json_response({"header": {"resultCode": "00"}, "body": {"totalCount": 0, "items": ""}}))
    r = client.get(f"{BASE}/search", params={"product_name": "zzz"})
    assert r.status_code == 200
    assert r.json() == {"total_count": 0, "page": 1, "page_size": 10, "items": []}


def test_search_include_raw(make_client):
    client = make_client(lambda r: json_response(ok_payload([SAMPLE_ITEM])))
    items = client.get(f"{BASE}/search", params={"product_name": "x", "include_raw": "true"}).json()["items"]
    assert items[0]["raw"]["PRDUCT"].strip() == "테스트 비타민C"


def test_verify_uses_the_detail_operation_with_exact_filter(make_client):
    seen: list[httpx.Request] = []

    def handler(request):
        seen.append(request)
        return json_response(ok_payload([SAMPLE_ITEM]))

    client = make_client(handler)
    r = client.get(f"{BASE}/201900001234")
    assert r.status_code == 200
    body = r.json()
    assert body["verified"] is True and body["report_no"] == "201900001234"
    assert body["product"]["company_name"] == "테스트제약(주)"
    assert body["product"]["intake_precautions"] == "특이체질은 성분을 확인 후 섭취"
    assert seen[0].url.path.endswith("/getHtfsItem01")
    assert seen[0].url.params["STTEMNT_NO"] == "201900001234"


def test_verify_ignores_non_exact_upstream_matches(make_client):
    other = {**SAMPLE_ITEM, "STTEMNT_NO": "2019000012345"}  # substring-style upstream match
    client = make_client(lambda r: json_response(ok_payload([other])))
    r = client.get(f"{BASE}/201900001234")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "report_not_found"


def test_verify_not_found_when_empty(make_client):
    client = make_client(lambda r: json_response(ok_payload([])))
    assert client.get(f"{BASE}/999").status_code == 404


def test_verify_rejects_malformed_report_no(make_client):
    client = make_client(lambda r: json_response(ok_payload([])))
    assert client.get(f"{BASE}/bad%20id").status_code == 422
    assert client.get(f"{BASE}/{'1' * 41}").status_code == 422


def test_search_route_not_shadowed_by_report_no(make_client):
    client = make_client(lambda r: json_response(ok_payload([SAMPLE_ITEM])))
    # /search without filters must hit the search handler (422 missing_filter), not verify("search").
    assert client.get(f"{BASE}/search").json()["error"]["code"] == "missing_filter"


def test_detail_operation_override_is_used_when_configured(make_client, monkeypatch):
    monkeypatch.setenv("HTFS_DETAIL_OPERATION", "getDetailExample")
    get_settings.cache_clear()
    seen: list[httpx.Request] = []

    def handler(request):
        seen.append(request)
        return json_response(ok_payload([SAMPLE_ITEM]))

    client = make_client(handler)
    assert client.get(f"{BASE}/201900001234").status_code == 200
    assert seen[0].url.path.endswith("/getDetailExample")
    assert seen[0].url.params["STTEMNT_NO"] == "201900001234"


def test_verify_without_detail_operation_is_503(make_client, monkeypatch):
    monkeypatch.setenv("HTFS_DETAIL_OPERATION", " ")
    get_settings.cache_clear()
    client = make_client(lambda r: json_response(ok_payload([SAMPLE_ITEM])))
    r = client.get(f"{BASE}/201900001234")
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "detail_operation_not_configured"


# ---- upstream failure handling -------------------------------------------------------------


def test_missing_service_key_returns_503(make_client, monkeypatch):
    monkeypatch.delenv("DATA_GO_KR_SERVICE_KEY")
    get_settings.cache_clear()
    client = make_client(lambda r: json_response(ok_payload([])))
    r = client.get(f"{BASE}/search", params={"product_name": "x"})
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "service_key_not_configured"


def test_upstream_auth_error_is_502_and_key_not_leaked(make_client):
    payload = {
        "OpenAPI_ServiceResponse": {
            "cmmMsgHeader": {
                "errMsg": "SERVICE ERROR",
                "returnAuthMsg": f"SERVICE_KEY_IS_NOT_REGISTERED_ERROR {SERVICE_KEY}",
                "returnReasonCode": "30",
            }
        }
    }
    client = make_client(lambda r: json_response(payload))
    r = client.get(f"{BASE}/search", params={"product_name": "x"})
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "upstream_error"
    assert SERVICE_KEY not in r.text


def test_upstream_result_code_error(make_client):
    client = make_client(lambda r: json_response({"header": {"resultCode": "99", "resultMsg": "boom"}, "body": {}}))
    r = client.get(f"{BASE}/search", params={"product_name": "x"})
    assert r.status_code == 502 and "99" in r.json()["error"]["message"]


def test_upstream_non_json_is_502(make_client):
    xml = "<OpenAPI_ServiceResponse><cmmMsgHeader><errMsg>SERVICE ERROR</errMsg></cmmMsgHeader></OpenAPI_ServiceResponse>"
    client = make_client(lambda r: httpx.Response(200, text=xml))
    r = client.get(f"{BASE}/search", params={"product_name": "x"})
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "upstream_invalid_response"


def test_upstream_http_error_is_502(make_client):
    client = make_client(lambda r: json_response({"message": "nope"}, status=403))
    r = client.get(f"{BASE}/search", params={"product_name": "x"})
    assert r.status_code == 502 and r.json()["error"]["code"] == "upstream_http_error"


def test_upstream_timeout_is_504_and_url_not_leaked(make_client):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        raise httpx.ReadTimeout("timed out", request=request)

    client = make_client(handler)
    r = client.get(f"{BASE}/search", params={"product_name": "x"})
    assert r.status_code == 504
    assert r.json()["error"]["code"] == "upstream_timeout"
    assert SERVICE_KEY not in r.text
    assert calls["n"] == 2  # one retry by default


def test_upstream_5xx_is_retried_once_then_succeeds(make_client):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(503, text="busy")
        return json_response(ok_payload([SAMPLE_ITEM]))

    client = make_client(handler)
    assert client.get(f"{BASE}/search", params={"product_name": "x"}).status_code == 200
    assert calls["n"] == 2


def test_upstream_connection_error_is_502(make_client):
    def handler(request):
        raise httpx.ConnectError("refused", request=request)

    client = make_client(handler)
    r = client.get(f"{BASE}/search", params={"product_name": "x"})
    assert r.status_code == 502 and r.json()["error"]["code"] == "upstream_unreachable"
    assert SERVICE_KEY not in r.text
