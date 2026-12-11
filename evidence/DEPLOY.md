# Deployment evidence — 2026-12-12

| Step | Result |
|---|---|
| data.go.kr 15056760 활용신청 (inventorintp) | 자동승인, 개발계정 10,000 calls/day, licence 제한 없음 |
| Live upstream probe | 200 OK, `totalCount` 46,807 (fixtures in `tests/fixtures/`) |
| pytest | 45 passed |
| GitHub | https://github.com/InventorINTP/kr-supplement-verify-api (public, main) |
| Render | service `srv-dce7j9mq1p3s73dih3e0`, free plan, oregon, https://kr-supplement-verify-api.onrender.com |
| Render env | `DATA_GO_KR_SERVICE_KEY`, `RAPIDAPI_PROXY_SECRET`, `REQUIRE_PROXY_SECRET=true`, `UPSTREAM_TIMEOUT_SECONDS=30` |
| Direct production calls | `/health` 200 (0.09s), search 200 (0.86s, total_count 3335), verify 200, unknown number 404, no gateway secret 401 |
| RapidAPI | project `Korea Supplement Verify API`, version 1.0.0, PUBLIC, https://rapidapi.com/inventorintp/api/korea-supplement-verify-api1 |
| RapidAPI plans | BASIC $0 / 100 req/mo, PRO $19 / 1,000, ULTRA $79 / 10,000 |
| RapidAPI gateway calls | verifySupplement 200 OK 5,547 ms; searchSupplements 200 OK 10,961 ms, `total_count` 3335, 10 rows with Korean names |

RapidAPI proxy secret for this API is stored in the vault as `RAPIDAPI_PROXY_SECRET_SUPPLEMENT`
(the first API uses `RAPIDAPI_PROXY_SECRET`).
