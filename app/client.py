from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

import httpx

from .config import Settings
from .errors import ApiError
from .mapping import extract_items, map_item
from .models import Supplement

logger = logging.getLogger("kr_supplement_verify")

_XML_MSG = re.compile(r"<(returnAuthMsg|errMsg|resultMsg)>([^<]{1,200})</\1>")
# resultCode "03" is NODATA_ERROR on data.go.kr services.
_OK_CODES = {"00", "0", "03"}


class HtfsClient:
    """Thin async client for the data.go.kr HtfsInfoService03 OpenAPI.

    Never logs or returns the service key, and never surfaces httpx exceptions (which embed the URL).
    """

    def __init__(self, http: httpx.AsyncClient, settings: Settings) -> None:
        self._http = http
        self._settings = settings

    def _redact(self, text: str) -> str:
        key = self._settings.service_key_value()
        return text.replace(key, "***") if key else text

    async def _get(self, url: str, params: dict[str, Any]) -> httpx.Response:
        retries = max(0, self._settings.upstream_retries)
        for attempt in range(retries + 1):
            last = attempt == retries
            try:
                resp = await self._http.get(url, params=params)
            except httpx.TimeoutException:
                if last:
                    raise ApiError(504, "upstream_timeout", "The upstream MFDS API timed out.") from None
                continue
            except httpx.HTTPError:
                if last:
                    raise ApiError(502, "upstream_unreachable", "The upstream MFDS API is unreachable.") from None
                continue
            if resp.status_code >= 500 and not last:
                continue
            return resp
        raise ApiError(502, "upstream_unreachable", "The upstream MFDS API is unreachable.")  # pragma: no cover

    async def call(self, operation: str, params: dict[str, Any]) -> tuple[int, list[dict[str, Any]]]:
        key = self._settings.service_key_value()
        if not key:
            raise ApiError(503, "service_key_not_configured", "DATA_GO_KR_SERVICE_KEY is not configured.")

        url = f"{self._settings.htfs_base_url.rstrip('/')}/{operation}"
        query = {**params, "ServiceKey": key, "type": "json"}
        resp = await self._get(url, query)

        try:
            payload = resp.json()
        except ValueError:
            match = _XML_MSG.search(resp.text or "")
            detail = f": {self._redact(match.group(2))}" if match else ""
            raise ApiError(
                502, "upstream_invalid_response", f"Upstream returned a non-JSON response (HTTP {resp.status_code}){detail}."
            ) from None

        if not isinstance(payload, dict):
            raise ApiError(502, "upstream_invalid_response", "Upstream returned an unexpected JSON shape.")

        # Gateway-level errors (bad / unregistered key, quota, ...).
        if "OpenAPI_ServiceResponse" in payload:
            hdr = (payload["OpenAPI_ServiceResponse"] or {}).get("cmmMsgHeader") or {}
            msg = self._redact(str(hdr.get("returnAuthMsg") or hdr.get("errMsg") or "unknown error"))
            raise ApiError(502, "upstream_error", f"Upstream rejected the request: {msg} (code {hdr.get('returnReasonCode')}).")

        if resp.status_code != 200:
            raise ApiError(502, "upstream_http_error", f"Upstream returned HTTP {resp.status_code}.")

        payload = payload.get("response", payload)
        header = payload.get("header") or {}
        code = str(header.get("resultCode", "00"))
        if code not in _OK_CODES:
            msg = self._redact(str(header.get("resultMsg") or "unknown error"))
            raise ApiError(502, "upstream_error", f"Upstream error {code}: {msg}")

        body = payload.get("body") or {}
        try:
            total = int(body.get("totalCount") or 0) if isinstance(body, dict) else 0
        except (TypeError, ValueError):
            total = 0
        return total, extract_items(body)


class SupplementService:
    """Two verified upstream operations, each used only for what it actually supports.

    * ``getHtfsList01`` (list)   — filters by ``Prduct`` / ``Entrps``; returns report_no,
      product_name, company_name, registered_date only.
    * ``getHtfsItem01`` (detail) — filters by ``STTEMNT_NO`` (exact); returns the full record.

    ``getHtfsItem01`` ignores ``Prduct`` / ``Entrps`` upstream, so a search that hit it would
    return the entire registry instead of matches. Both facts were confirmed against the live
    service (46,807 records) on 2026-12-12.
    """

    def __init__(self, client: HtfsClient, settings: Settings) -> None:
        self._client = client
        self._settings = settings

    async def search(
        self,
        product_name: str | None,
        company_name: str | None,
        page: int,
        page_size: int,
        include_raw: bool = False,
        include_detail: bool = False,
    ) -> tuple[int, list[Supplement]]:
        params: dict[str, Any] = {"pageNo": page, "numOfRows": page_size}
        if product_name:
            params["Prduct"] = product_name  # (sic) spelled this way by the upstream API
        if company_name:
            params["Entrps"] = company_name
        total, items = await self._client.call(self._settings.htfs_list_operation, params)

        if not include_detail:
            return total, [map_item(i, include_raw) for i in items]

        report_nos = [r for r in ((i.get("STTEMNT_NO") if isinstance(i, dict) else None) for i in items) if r]
        details = await self._details([str(r).strip() for r in report_nos])
        out: list[Supplement] = []
        for item in items:
            report_no = str(item.get("STTEMNT_NO") or "").strip()
            full = details.get(report_no.casefold())
            out.append(map_item(full, include_raw) if full is not None else map_item(item, include_raw))
        return total, out

    async def _details(self, report_nos: list[str]) -> dict[str, dict[str, Any]]:
        """Fetch full records for a bounded set of report numbers, keyed by casefolded number.

        A detail lookup that fails for one record degrades that row to its list-level fields
        instead of failing the whole search.
        """
        operation = self._settings.htfs_detail_operation.strip()
        if not operation or not report_nos:
            return {}
        gate = asyncio.Semaphore(max(1, self._settings.detail_concurrency))

        async def one(report_no: str) -> tuple[str, dict[str, Any] | None]:
            async with gate:
                try:
                    _, rows = await self._client.call(operation, {"STTEMNT_NO": report_no, "pageNo": 1, "numOfRows": 5})
                except ApiError:
                    logger.warning("detail lookup failed for report_no=%s", report_no)
                    return report_no, None
            for row in rows:
                if str(row.get("STTEMNT_NO") or "").strip().casefold() == report_no.casefold():
                    return report_no, row
            return report_no, None

        results = await asyncio.gather(*(one(r) for r in report_nos))
        return {key.casefold(): row for key, row in results if row is not None}

    async def get_by_report_no(self, report_no: str, include_raw: bool = False) -> Supplement | None:
        operation = self._settings.htfs_detail_operation.strip()
        if not operation:
            raise ApiError(503, "detail_operation_not_configured", "No detail operation is configured.")
        params: dict[str, Any] = {"STTEMNT_NO": report_no, "pageNo": 1, "numOfRows": 5}
        _, items = await self._client.call(operation, params)
        wanted = report_no.strip().casefold()
        for item in items:
            mapped = map_item(item, include_raw)
            # The upstream filter is already an exact match, but a record is only "verified"
            # when the returned number itself is the one that was asked for.
            if mapped.report_no and mapped.report_no.casefold() == wanted:
                return mapped
        return None
