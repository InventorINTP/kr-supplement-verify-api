# MCP and n8n examples — Korea Supplement Verify API

Copy-paste material for putting this API into an agent or a workflow. Everything below was run against the live service on **2026-12-12 (KST)**; the verification log is at the end.

This service has **no MCP endpoint of its own**. If an agent has to call it, wrap the REST call in n8n's MCP Server Trigger (§3.3) — it takes five minutes and no code.

---

## 0. What you are connecting to

| Route | Base URL | Auth | Notes |
|---|---|---|---|
| RapidAPI (recommended) | `https://korea-supplement-verify-api1.p.rapidapi.com` | `x-rapidapi-key` + `x-rapidapi-host` | listing: <https://rapidapi.com/inventorintp/api/korea-supplement-verify-api1> |
| Render origin | `https://kr-supplement-verify-api.onrender.com` | `X-RapidAPI-Proxy-Secret: <secret>` | the origin fails closed (`401 invalid_gateway_secret`) without the RapidAPI firewall header; the gateway adds it for you |

| Method · path | What |
|---|---|
| `GET /v1/kr/supplements/search` | search by `product_name` and/or `company_name`; `page`, `page_size`, `detail`, `include_raw` |
| `GET /v1/kr/supplements/{report_no}` | one 품목제조관리번호 (exact match, else `404 report_not_found`) |
| `GET /health` | liveness, no auth |

The registry is the MFDS **Health Functional Food Information** OpenAPI (data.go.kr 15056760) — **46,807 registered products** as of 2026-12-12. Values stay Korean exactly as published; field names are English.

A search row without `detail` carries the four list fields (`report_no`, `product_name`, `company_name`, `registered_date`) and `null` for the rest:

```json
{"total_count": 3335, "page": 1, "page_size": 2, "items": [
  {"report_no": "201100200015", "product_name": "6년근 고려홍삼정 PREMIUM",
   "company_name": "주식회사 성윤 에프엔지(F&G)", "registered_date": "20150522",
   "appearance": null, "intake_method": null, "functionality": null}}]}
```

`detail=true` fills every field — `appearance`, `intake_method`, `intake_precautions`, `functionality`, `standards_and_specifications`, `shelf_life`, `storage_method` — at the cost of one upstream lookup per row, so `page_size` is capped at **20**.

---

## 1. cURL — search, then verify

```bash
# search one company's registered products, with full label text
curl -s "https://korea-supplement-verify-api1.p.rapidapi.com/v1/kr/supplements/search?company_name=%EC%A2%85%EA%B7%BC%EB%8B%B9&page_size=20&detail=true" \
  -H "x-rapidapi-key: $RAPIDAPI_KEY" \
  -H "x-rapidapi-host: korea-supplement-verify-api1.p.rapidapi.com"

# verify one report number
curl -s "https://korea-supplement-verify-api1.p.rapidapi.com/v1/kr/supplements/201100200015" \
  -H "x-rapidapi-key: $RAPIDAPI_KEY" \
  -H "x-rapidapi-host: korea-supplement-verify-api1.p.rapidapi.com"
```

The detail answer is `{"verified": true, "report_no": "…", "product": { …all label fields… }}`; a number that is not in the registry is:

```json
{"error": {"code": "report_not_found", "message": "No product found for report number 999999999999."}}
```

`product_name` and `company_name` are **substring** matches, so `홍삼` works for every red-ginseng product (3,335 rows). `report_no` is an exact match — a partial number returns nothing.

---

## 2. MCP — what an agent can use today

There is no hosted MCP server for this API yet. Two workable routes:

1. **n8n MCP Server Trigger** — wrap the search/detail call as a tool in five minutes (§3.3). This is the fastest path and keeps the RapidAPI key on your side.
2. **Apify Actor** — if you want pay-per-record billing with no server of your own, the sibling Korean actors (`inventorintp/korea-mfds-cosmetics-compliance-check`, `inventorintp/korea-corporate-kyb-radar`, `inventorintp/korea-trade-hs-radar`) show the shape these Actors take on `https://mcp.apify.com`. A supplement Actor does not exist yet.

For Claude Desktop the connector would simply be your n8n MCP URL:

```json
{
  "mcpServers": {
    "korea-supplement-verify": {
      "url": "https://YOUR-N8N-HOST/mcp/supplement-verify",
      "headers": { "Authorization": "Bearer YOUR_N8N_MCP_TOKEN" }
    }
  }
}
```

(Cursor takes the same block in `.cursor/mcp.json`.)

---

## 3. n8n

### 3.1 HTTP Request node — search with full label text

| Field | Value |
|---|---|
| Method | `GET` |
| URL | `https://korea-supplement-verify-api1.p.rapidapi.com/v1/kr/supplements/search` |
| Send Query Parameters | `company_name` = `종근당`, `page_size` = `20`, `detail` = `true` |
| Header | `x-rapidapi-key` = your RapidAPI key |
| Header | `x-rapidapi-host` = `korea-supplement-verify-api1.p.rapidapi.com` |

```json
{
  "parameters": {
    "method": "GET",
    "url": "https://korea-supplement-verify-api1.p.rapidapi.com/v1/kr/supplements/search",
    "sendQuery": true,
    "queryParameters": {
      "parameters": [
        {"name": "company_name", "value": "종근당"},
        {"name": "page_size", "value": "20"},
        {"name": "detail", "value": "true"}
      ]
    },
    "sendHeaders": true,
    "headerParameters": {
      "parameters": [
        {"name": "x-rapidapi-key", "value": "YOUR_RAPIDAPI_KEY"},
        {"name": "x-rapidapi-host", "value": "korea-supplement-verify-api1.p.rapidapi.com"}
      ]
    },
    "options": {"timeout": 60000}
  },
  "name": "Supplement search",
  "type": "n8n-nodes-base.httpRequest",
  "typeVersion": 4.2,
  "position": [260, 300]
}
```

Keep `detail=false` (the default) when you only need to know *whether* a product is registered — it is one upstream call instead of up to 20, and much faster.

### 3.2 Importable workflow

**Workflows → ⋯ → Import from File** → [`n8n/supplement-search-watch.json`](n8n/supplement-search-watch.json):

- Schedule (daily 09:00) → HTTP Request (search, `detail=true`, `page_size=20`) → Code that turns the rows into a summary (count, product names, functionality claims) → Slack node *(disabled until you pick a credential and channel)*.

Replace `YOUR_RAPIDAPI_KEY`, set the `company_name` you want to watch, then enable Slack.

### 3.3 Expose it as an MCP tool with n8n (no code)

1. Add an **MCP Server Trigger** node, transport **Streamable HTTP**, path `supplement-verify`, with Bearer or Header auth.
2. Attach an **HTTP Request tool** node: `GET` the search URL, query parameters `company_name = {{ $json.company_name }}` style pass-through (or `product_name`), `detail = true`, `page_size = 20`, the two RapidAPI headers, and this description: *"Look up Korea's registered health-functional-food products by company or product name. Returns the registered label: functionality claims, intake method, precautions, standards."*
3. Publish and point the agent at the production MCP URL (§2).

Because a search costs one RapidAPI call, an agent that pages through the registry can run up a bill — cap it by keeping `page_size` at 20 and telling the agent in the tool description to search, not enumerate.

---

## 4. Gotchas

- **`detail=true` is capped at `page_size=20`** and costs one upstream lookup per row. Above 20 rows, page through with `page` instead.
- **Only one of `product_name` / `company_name` is required**; sending neither returns `422`.
- **`report_no` is exact.** `2011002000` returns nothing; use the full 14-digit 품목제조관리번호.
- **`registered_date` is `YYYYMMDD` and can be in the future** — the upstream keeps planned dates. Do not treat it as "first sold".
- **No match is not an error**: `total_count: 0` with `resultCode 00` upstream, `{"total_count": 0, "items": []}` here.
- **This is registry data, not safety advice.** A registered product is a registered product; the API says nothing about whether it works.

---

## 5. What was verified (2026-12-12, KST)

| Check | Result |
|---|---|
| `GET /health` on the Render origin | `200 {"status":"ok","version":"1.0.0"}` |
| Search without the firewall header | `401 {"error":{"code":"invalid_gateway_secret",…}}` (fail-closed) |
| `GET /v1/kr/supplements/search?product_name=홍삼&page_size=2` with the gateway secret | `200`, `total_count: 3335`, list fields filled, detail fields `null` |
| `…?company_name=종근당&page_size=2&detail=true` | `200`, `total_count: 255`, `functionality` and `standards_and_specifications` filled |
| `GET /v1/kr/supplements/201100200015` | `200`, `verified: true`, full label |
| `GET /v1/kr/supplements/999999999999` | `404 report_not_found` |
| `korea-supplement-verify-api1.p.rapidapi.com` | `401 Invalid API key` without a key, i.e. the listing is live |

Not executed: an end-to-end call with a RapidAPI **buyer** key — the live calls above carried the gateway's own firewall header, which is the path the gateway uses for buyers.
