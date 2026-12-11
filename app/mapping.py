"""Mapping of upstream (Korean API) records to the English response model.

VERIFIED against the live service on 2026-12-12 (46,807 records). Every alias below is the
field name the API actually returns, in both operations:

    health functional food list   (getHtfsList01): ENTRPS PRDUCT STTEMNT_NO REGIST_DT
    health functional food detail (getHtfsItem01): the four above plus
        DISTB_PD SUNGSANG SRV_USE PRSRV_PD INTAKE_HINT1 MAIN_FNCTN BASE_STANDARD

Two observations from the live data are handled here:
  * PRDUCT values often carry a leading space (" 6년근 고려홍삼정"), which is stripped.
  * Some records carry text with CR/LF padding; only outer whitespace is stripped, because
    newlines inside intake instructions and specifications are meaningful.

Lookup stays case-insensitive and tolerant: a missing field yields `null`, never an error.
Call with include_raw=true to see the exact upstream record.
"""

from __future__ import annotations

from typing import Any

from .models import Supplement

FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "report_no": ("STTEMNT_NO",),
    "product_name": ("PRDUCT",),
    "company_name": ("ENTRPS",),
    "registered_date": ("REGIST_DT",),
    "appearance": ("SUNGSANG",),
    "intake_method": ("SRV_USE",),
    "intake_precautions": ("INTAKE_HINT1",),
    "functionality": ("MAIN_FNCTN",),
    "standards_and_specifications": ("BASE_STANDARD",),
    "shelf_life": ("DISTB_PD",),
    "storage_method": ("PRSRV_PD",),
}


def _clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def map_item(item: dict[str, Any], include_raw: bool = False) -> Supplement:
    lowered = {str(k).lower(): v for k, v in item.items()}
    data: dict[str, Any] = {}
    for field, aliases in FIELD_ALIASES.items():
        value = None
        for alias in aliases:
            value = _clean(lowered.get(alias.lower()))
            if value is not None:
                break
        data[field] = value
    if include_raw:
        data["raw"] = item
    return Supplement(**data)


def extract_items(body: Any) -> list[dict[str, Any]]:
    """Normalise the several shapes data.go.kr uses for `body.items`.

    The live service returns `"items": [{"item": {...}}, ...]`; with no matches it omits the
    `items` key entirely (resultCode is still "00"), so an empty list is the normal no-data case.
    """
    if not isinstance(body, dict):
        return []
    items = body.get("items")
    if not items:
        return []
    if isinstance(items, dict):
        items = items.get("item", [])
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list):
        return []
    out: list[dict[str, Any]] = []
    for entry in items:
        if isinstance(entry, dict) and isinstance(entry.get("item"), dict):
            entry = entry["item"]
        if isinstance(entry, dict):
            out.append(entry)
    return out
