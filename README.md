# Korea Supplement Verify API (kr-supplement-verify-api)

[![RapidAPI — free tier 100 requests/month](https://img.shields.io/badge/RapidAPI-Try%20free%20%C2%B7%20100%20req%2Fmo-0072FF?logo=rapid&logoColor=white)](https://rapidapi.com/inventorintp/api/korea-supplement-verify-api1)

**▶ Try it on RapidAPI — free tier 100 requests/month, hosted and key-managed by RapidAPI:** <https://rapidapi.com/inventorintp/api/korea-supplement-verify-api1>

### 30-second quickstart (RapidAPI — no deploy)

Subscribe to the free BASIC plan on [RapidAPI](https://rapidapi.com/inventorintp/api/korea-supplement-verify-api1), copy your `x-rapidapi-key`, then run:

```bash
curl -s "https://korea-supplement-verify-api1.p.rapidapi.com/v1/kr/supplements/search?product_name=%ED%99%8D%EC%82%BC&page_size=2&detail=true" \
  -H "x-rapidapi-host: korea-supplement-verify-api1.p.rapidapi.com" \
  -H "x-rapidapi-key: YOUR_RAPIDAPI_KEY"
```

```python
import requests

response = requests.get(
    "https://korea-supplement-verify-api1.p.rapidapi.com/v1/kr/supplements/search",
    headers={
        "x-rapidapi-host": "korea-supplement-verify-api1.p.rapidapi.com",
        "x-rapidapi-key": "YOUR_RAPIDAPI_KEY",
    },
    params={"product_name": "홍삼", "page_size": 2, "detail": "true"},
    timeout=60,
)
print(response.json()["total_count"])   # every red-ginseng product: 3,335 rows (2026-12-12)
# → 3,335
```

**Plans**

| Plan | Price | Requests / month |
|---|---|---|
| BASIC | $0 | 100 |
| PRO | $19 | 1,000 |
| ULTRA | $79 | 10,000 |

Quotas are enforced per month with no overage fee: a request beyond the quota is refused until the next period. The free-tier backend runs on a Render instance that may sleep when idle, so the first call after a quiet period can take ~15–30 s; later calls are fast.


English JSON wrapper (FastAPI) around the Korean MFDS **Health Functional Food Information**
OpenAPI (data.go.kr dataset **15056760**, `https://apis.data.go.kr/1471000/HtfsInfoService03`).
**46,807 registered products** as of 2026-12-12.

## MCP · n8n copy-paste examples

- [examples/mcp-n8n.md](examples/mcp-n8n.md) — curl for search and verify, the MCP routes that work today (n8n MCP Server Trigger wrapper; Claude Desktop / Cursor `mcpServers` JSON), n8n HTTP Request settings, and the importable workflow [`examples/n8n/supplement-search-watch.json`](examples/n8n/supplement-search-watch.json).

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness (public) |
| GET | `/v1/kr/supplements/search?product_name=&company_name=&page=&page_size=&detail=&include_raw=` | Search; at least one of `product_name` / `company_name` required |
| GET | `/v1/kr/supplements/{report_no}` | Verify one 품목제조관리번호 (exact match, else 404) |

All except `/health`, `/docs`, `/redoc`, `/openapi.json` require the `X-RapidAPI-Proxy-Secret` header.

Response fields: `report_no`, `product_name`, `company_name`, `registered_date`, `appearance`, `intake_method`,
`intake_precautions`, `functionality`, `standards_and_specifications`, `shelf_life`, `storage_method`, `raw`.
Errors are always `{"error": {"code", "message"}}`.

`detail=true` fills every field for each search row (one upstream lookup per row, so `page_size` is capped
at 20); without it a search row carries the four list fields and the rest are `null`.

```bash
curl -H "X-RapidAPI-Proxy-Secret: $SECRET" \
  "https://<host>/v1/kr/supplements/search?product_name=%ED%99%8D%EC%82%BC&page_size=2&detail=true"
curl -H "X-RapidAPI-Proxy-Secret: $SECRET" \
  "https://<host>/v1/kr/supplements/20140017002183"
```

## Environment variables

| Name | Required | Notes |
|---|---|---|
| `DATA_GO_KR_SERVICE_KEY` | yes | Portal key; Encoding or Decoding form both work. Never hard-coded. |
| `RAPIDAPI_PROXY_SECRET` | yes (prod) | If unset, protected endpoints return 503 (fail closed). |
| `REQUIRE_PROXY_SECRET` | no | `false` = skip the check when no secret is set (local dev only). |
| `HTFS_LIST_OPERATION` | no | default `getHtfsList01` |
| `HTFS_DETAIL_OPERATION` | no | default `getHtfsItem01` |
| `UPSTREAM_TIMEOUT_SECONDS`, `UPSTREAM_RETRIES` | no | default 10 / 1 |
| `MAX_DETAIL_ROWS`, `DETAIL_CONCURRENCY` | no | default 20 / 5 |

## Run

```bash
pip install -r requirements-dev.txt
cp .env.example .env   # fill in values
uvicorn app.main:app --reload
pytest
python scripts/export_openapi.py   # regenerate openapi.yaml after API changes (a test checks it is in sync)
```

Deploy: push to GitHub, create a Render Blueprint from `render.yaml`, set the two secrets in the dashboard,
then point the RapidAPI gateway at the Render URL.

## Verified against the live upstream (2026-12-12)

Confirmed by real calls with the portal key, on 46,807 records:

1. **Two operations, two different jobs.** `getHtfsList01` (목록조회) filters by `Prduct` / `Entrps` and
   returns **4 fields**; `getHtfsItem01` (상세정보조회) filters by `STTEMNT_NO` and returns **11 fields**.
   Using `getHtfsItem01` for a search returns the whole registry — it silently ignores `Prduct` / `Entrps`
   (verified: a search for one company returned `totalCount 46807`). `getHtfsList01` likewise ignores
   `STTEMNT_NO`. Each operation is therefore used only for what it actually supports.
2. **Response field names** are exactly `ENTRPS PRDUCT STTEMNT_NO REGIST_DT DISTB_PD SUNGSANG SRV_USE
   PRSRV_PD INTAKE_HINT1 MAIN_FNCTN BASE_STANDARD`; `app/mapping.py` maps them one to one.
   `PRDUCT` values often carry a leading space, which is stripped.
3. **`items` shape** is `[{"item": {...}}, ...]`; with no matches the key is omitted and `resultCode` is
   still `"00"` with `totalCount: 0` — so "no data" is a normal empty result, not an error.
4. **Filter semantics**: `Prduct` / `Entrps` are substring matches; `STTEMNT_NO` is an exact match
   (a partial number returns 0 rows), and `/v1/kr/supplements/{report_no}` still requires the returned
   number to equal the requested one.
5. **Paging** works past page 100 (`pageNo=469&numOfRows=100` returns rows); `numOfRows` up to 500 accepted.
6. **Quota**: 10,000 requests/day on the development account (auto-approved); licence "이용허락범위 제한 없음".
7. **`REGIST_DT`** is an 8-digit `YYYYMMDD` string and is returned untouched (some rows carry future dates,
   because the upstream keeps planned dates).

Test fixtures under `tests/fixtures/` are verbatim key-free responses captured from the live service
(`tests/test_live_response_shape.py` locks the shape above).

This service returns registry data only. It is not medical advice and does not certify a product's safety.

---

## More regulatory APIs from ClearLabel Labs

| API | What it screens | RapidAPI |
|---|---|---|
| **Regulatory Data API** | Korea MFDS cosmetics + food recalls / inspection failures / enforcement, openFDA aesthetic devices, SEC EDGAR — REST + MCP | [Try free](https://rapidapi.com/inventorintp/api/regulatory-data-api) |
| **Global Cosmetic Compliance API** | Cosmetic ingredients across US, EU CosIng and Korea MFDS Notice 2026-19 | [Try free](https://rapidapi.com/inventorintp/api/global-cosmetic-compliance-api) |
| **Global Supplement Compliance API** | Supplement ingredients and disease claims (US FDA / EU / Korea) | [Try free](https://rapidapi.com/inventorintp/api/global-supplement-compliance-api) |
| **FDA MedSpa Device Warning API** | 510(k) clearances, MAUDE adverse events, recalls, warning letters | [Try free](https://rapidapi.com/inventorintp/api/fda-medspa-device-warning-api) |
| **US Healthcare HIPAA FTC Guard** | HIPAA PHI and FTC 16 CFR 465 pre-publication check for review replies and promotions | [Try free](https://rapidapi.com/inventorintp/api/us-healthcare-hipaa-ftc-guard) |
| **Global Sanctions KYB Bridge** | OFAC SDN, EU list, GLEIF LEI, Korea NTS/FSC registry | [Try free](https://rapidapi.com/inventorintp/api/global-sanctions-kyb-bridge) |
| **Korea Supplement Verify API** | 46,807 MFDS health-functional-food products | [Try free](https://rapidapi.com/inventorintp/api/korea-supplement-verify-api1) |
| **Korea Business Verify API** | NTS business registration status, single + batch (100) | [Try free](https://rapidapi.com/inventorintp/api/korea-business-verify-api) |

All are free to try (100 requests / month) and live on RapidAPI.
