from __future__ import annotations

from app.config import Settings
from app.mapping import extract_items, map_item

from .conftest import SAMPLE_ITEM


def test_maps_all_fields_to_english_names():
    s = map_item(SAMPLE_ITEM)
    assert s.report_no == "201900001234"
    assert s.product_name == "테스트 비타민C"
    assert s.company_name == "테스트제약(주)"
    assert s.registered_date == "20190101"
    assert s.appearance == "황색의 정제"
    assert s.intake_method == "1일 1회, 1회 2정 섭취"
    assert s.intake_precautions == "특이체질은 성분을 확인 후 섭취"
    assert s.functionality == "항산화에 필요"
    assert s.standards_and_specifications == "비타민C: 표시량의 80~150%"
    assert s.shelf_life == "제조일로부터 24개월"
    assert s.storage_method == "직사광선을 피해 보관"
    assert s.raw is None


def test_lookup_is_case_insensitive_and_strips():
    s = map_item({"sttemnt_no": "  123  ", "Prduct": "x", "ENTRPS": "   "})
    assert s.report_no == "123"
    assert s.product_name == "x"
    assert s.company_name is None


def test_unknown_or_missing_fields_become_null_not_errors():
    s = map_item({"SOMETHING_ELSE": "1"})
    assert s.report_no is None and s.shelf_life is None


def test_non_string_values_are_stringified():
    assert map_item({"STTEMNT_NO": 12345}).report_no == "12345"


def test_include_raw():
    s = map_item(SAMPLE_ITEM, include_raw=True)
    assert s.raw == SAMPLE_ITEM


def test_extract_items_shapes():
    rec = {"STTEMNT_NO": "1"}
    assert extract_items({"items": [{"item": rec}]}) == [rec]
    assert extract_items({"items": [rec]}) == [rec]
    assert extract_items({"items": {"item": [rec, rec]}}) == [rec, rec]
    assert extract_items({"items": {"item": rec}}) == [rec]
    assert extract_items({"items": ""}) == []
    assert extract_items({"items": None}) == []
    assert extract_items({}) == []
    assert extract_items("garbage") == []


def test_service_key_is_url_decoded_once():
    s = Settings(data_go_kr_service_key="abc%2Bdef%3D%3D", _env_file=None)
    assert s.service_key_value() == "abc+def=="
    assert Settings(data_go_kr_service_key="plain+key==", _env_file=None).service_key_value() == "plain+key=="
    assert Settings(data_go_kr_service_key="  ", _env_file=None).service_key_value() is None
