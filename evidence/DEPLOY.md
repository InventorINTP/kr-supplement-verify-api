# Deployment evidence — 2026-12-12

| Step | Result |
|---|---|
| data.go.kr 15056760 활용신청 (inventorintp) | 개발단계 자동승인, 10,000 calls/day, 이용허락범위 제한 없음 |
| Live upstream probe | 200 OK, `totalCount` 46,807 (verbatim fixtures in `tests/fixtures/`) |
| pytest | 45 passed |
| GitHub | https://github.com/InventorINTP/kr-supplement-verify-api (public, `main`) |
| Render | service `srv-dce7j9mq1p3s73dih3e0`, **free** plan, oregon, https://kr-supplement-verify-api.onrender.com |
| Render env | `DATA_GO_KR_SERVICE_KEY`, `RAPIDAPI_PROXY_SECRET`, `REQUIRE_PROXY_SECRET=true`, `UPSTREAM_TIMEOUT_SECONDS=30` |
| Direct production calls | `/health` 200 (0.09s) · search 200 (0.86s, `total_count` 3335) · verify 200 (11 fields) · unknown number 404 · no gateway secret 401 |
| RapidAPI listing | **Korea Supplement Verify API**, Health and Fitness, version 1.0.0, **PUBLIC** — https://rapidapi.com/inventorintp/api/korea-supplement-verify-api1 |
| RapidAPI plans | BASIC $0 / 100 req per month · PRO $19 / 1,000 · ULTRA $79 / 10,000 (all Hard Limit) |
| RapidAPI docs | quick-start documentation published 2026-12-12 07:54 |
| RapidAPI gateway calls | verifySupplement 200 OK 5,547 ms · searchSupplements 200 OK 10,961 ms (`total_count` 3335, 10 rows) · verifySupplement re-checked after the plan change: 200 OK 9,398 ms |

## Notes

- This API's RapidAPI proxy secret is in the vault as `RAPIDAPI_PROXY_SECRET_SUPPLEMENT`
  (the first API keeps `RAPIDAPI_PROXY_SECRET`).
- The provider account itself is subscribed to the free BASIC plan only, so the public pricing
  page lists exactly three plans. A legacy "BASIC Deprecated" 500k plan (left over from the
  first project creation attempt, which had to be deleted because the OpenAPI 3.1 spec import
  produced no endpoints) is retired.
- The RapidAPI importer needs **OpenAPI 3.0.x**; the app's own `openapi.yaml` is 3.1, so
  `rapidapi/openapi-3.0.yaml` is the file to import when the spec changes.
- Gateway latency of 5–11 s comes from Render's free plan spinning down when idle; the direct
  service answers in under a second while warm. Starter ($7/month) removes the cold start.
