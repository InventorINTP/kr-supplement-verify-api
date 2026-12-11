"""Tests against payloads captured from the live upstream on 2026-12-12.

The fixtures are verbatim responses (no service key in any body) so the shape the wrapper was
built for cannot silently drift away from what the service really returns.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.mapping import extract_items, map_item

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "live_responses_2026-12-12.json"
LIVE = json.loads(FIXTURES.read_text(encoding="utf-8"))


def test_list_operation_returns_four_fields():
    rows = extract_items(LIVE["list"]["body"])
    assert len(rows) == 3
    assert set(rows[0]) == {"ENTRPS", "PRDUCT", "STTEMNT_NO", "REGIST_DT"}
    mapped = map_item(rows[0])
    assert mapped.product_name and mapped.company_name and mapped.report_no and mapped.registered_date
    assert mapped.functionality is None  # list rows never carry detail fields


def test_detail_operation_returns_eleven_fields():
    rows = extract_items(LIVE["detail"]["body"])
    assert len(rows) == 1
    assert set(rows[0]) == {
        "ENTRPS",
        "PRDUCT",
        "STTEMNT_NO",
        "REGIST_DT",
        "DISTB_PD",
        "SUNGSANG",
        "SRV_USE",
        "PRSRV_PD",
        "INTAKE_HINT1",
        "MAIN_FNCTN",
        "BASE_STANDARD",
    }
    mapped = map_item(rows[0])
    assert mapped.report_no == "20140017002183"
    assert mapped.product_name == "11종 혼합유산균"  # upstream pads with a leading space
    assert mapped.functionality and "유산균" in mapped.functionality
    assert mapped.intake_precautions and "전문가와 상담" in mapped.intake_precautions
    assert mapped.shelf_life == "제조일로부터 24개월까지"
    assert mapped.storage_method == "냉장조건"
    assert mapped.appearance and mapped.intake_method and mapped.standards_and_specifications


def test_no_data_responses_are_empty_not_errors():
    for key in ("detail_missing", "detail_partial_no", "list_nodata"):
        assert LIVE[key]["header"]["resultCode"] == "00"
        assert LIVE[key]["body"]["totalCount"] == 0
        assert extract_items(LIVE[key]["body"]) == []


def test_exact_report_number_match_is_required():
    # A partial report number returns nothing upstream, which is why verification is exact-only.
    wanted = extract_items(LIVE["detail"]["body"])[0]
    assert str(wanted["STTEMNT_NO"]).casefold() == "20140017002183"
    assert extract_items(LIVE["detail_partial_no"]["body"]) == []
