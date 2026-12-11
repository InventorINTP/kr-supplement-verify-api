from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Supplement(BaseModel):
    """One Korean health functional food product report, with English field names.

    The upstream list operation (`getHtfsList01`) returns only `report_no`, `product_name`,
    `company_name` and `registered_date`; every other field is `null` in a search row unless
    the request asked for `detail=true` or the record came from `/v1/kr/supplements/{report_no}`.
    """

    report_no: str | None = Field(None, description="Product manufacturing report number (품목제조관리번호).")
    product_name: str | None = Field(None, description="Product name (제품명), Korean as registered.")
    company_name: str | None = Field(None, description="Manufacturer / company name (업체명).")
    registered_date: str | None = Field(
        None, description="Registration date as returned upstream (등록일), the 8-digit form YYYYMMDD."
    )
    appearance: str | None = Field(None, description="Appearance / form (성상). Null in list-only rows.")
    intake_method: str | None = Field(None, description="Intake method and amount (섭취방법·섭취량). Null in list-only rows.")
    intake_precautions: str | None = Field(None, description="Intake precautions (섭취시 주의사항). Null in list-only rows.")
    functionality: str | None = Field(None, description="Main functionality claim (주된 기능성). Null in list-only rows.")
    standards_and_specifications: str | None = Field(
        None,
        description="Standards and specifications, including ingredient requirements (기준 및 규격). Null in list-only rows.",
    )
    shelf_life: str | None = Field(None, description="Distribution / expiry period (유통기한). Null in list-only rows.")
    storage_method: str | None = Field(
        None, description="Storage method / preservation period (보존 및 유통기한). Null in list-only rows."
    )
    raw: dict[str, Any] | None = Field(
        None, description="Unmodified upstream record. Only populated when include_raw=true."
    )


class SearchResponse(BaseModel):
    total_count: int = Field(..., description="Total matches reported by the upstream API.")
    page: int
    page_size: int
    items: list[Supplement]


class VerifyResponse(BaseModel):
    verified: bool = Field(..., description="True when an exact report number match exists upstream.")
    report_no: str
    product: Supplement


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[dict[str, Any]] | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody
