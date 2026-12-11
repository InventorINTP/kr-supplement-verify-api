from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import Depends, FastAPI, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse

from . import __version__
from .client import HtfsClient, SupplementService
from .config import Settings, get_settings
from .errors import ApiError
from .models import ErrorResponse, HealthResponse, SearchResponse, VerifyResponse
from .security import PROXY_SECRET_HEADER, ProxySecretMiddleware

logger = logging.getLogger("kr_supplement_verify")

DESCRIPTION = (
    "English JSON wrapper around the Korean MFDS (식품의약품안전처) Health Functional Food "
    "OpenAPI (data.go.kr dataset 15056760, 46,807 registered products). Look up and verify "
    "Korean dietary supplement product reports by report number, product name or company name. "
    "Search filters are substring matches upstream; report-number verification is an exact match. "
    "Text values (product names, claims, precautions) are returned as registered in Korean."
)

ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "Missing or invalid gateway secret."},
    422: {"model": ErrorResponse, "description": "Invalid request parameters."},
    502: {"model": ErrorResponse, "description": "Upstream MFDS API error."},
    503: {"model": ErrorResponse, "description": "Server is not configured."},
    504: {"model": ErrorResponse, "description": "Upstream MFDS API timed out."},
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    async with httpx.AsyncClient(
        timeout=settings.upstream_timeout_seconds,
        headers={"User-Agent": f"kr-supplement-verify-api/{__version__}"},
    ) as http:
        app.state.http = http
        yield


def get_http_client(request: Request) -> httpx.AsyncClient:
    return request.app.state.http


def get_service(
    http: httpx.AsyncClient = Depends(get_http_client),
    settings: Settings = Depends(get_settings),
) -> SupplementService:
    return SupplementService(HtfsClient(http, settings), settings)


def create_app() -> FastAPI:
    app = FastAPI(title="KR Supplement Verify API", version=__version__, description=DESCRIPTION, lifespan=lifespan)
    app.add_middleware(ProxySecretMiddleware)

    @app.exception_handler(ApiError)
    async def api_error_handler(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse({"error": {"code": exc.code, "message": exc.message}}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = [{"loc": [str(p) for p in e.get("loc", [])], "msg": str(e.get("msg", ""))} for e in exc.errors()]
        return JSONResponse(
            {"error": {"code": "validation_error", "message": "Invalid request parameters.", "details": details}},
            status_code=422,
        )

    @app.get("/health", response_model=HealthResponse, tags=["meta"], summary="Liveness check")
    async def health() -> HealthResponse:
        return HealthResponse(version=__version__)

    @app.get(
        "/v1/kr/supplements/search",
        response_model=SearchResponse,
        responses=ERROR_RESPONSES,
        tags=["supplements"],
        summary="Search Korean health functional food reports",
    )
    async def search_supplements(
        product_name: str | None = Query(None, max_length=100, description="Product name (제품명), partially matched by the upstream API."),
        company_name: str | None = Query(None, max_length=100, description="Company name (업체명), partially matched by the upstream API."),
        page: int = Query(1, ge=1, le=10000),
        page_size: int = Query(10, ge=1, le=100),
        detail: bool = Query(
            False,
            description=(
                "Return the full record (appearance, intake, functionality, specifications, ...) for each "
                "match instead of the four list fields. Costs one upstream lookup per row, so page_size "
                "is limited to 20 when detail=true."
            ),
        ),
        include_raw: bool = Query(False, description="Include the unmodified upstream record under `raw`."),
        service: SupplementService = Depends(get_service),
    ) -> SearchResponse:
        product = (product_name or "").strip() or None
        company = (company_name or "").strip() or None
        if not product and not company:
            raise ApiError(422, "missing_filter", "Provide at least one of product_name or company_name.")
        if detail and page_size > get_settings().max_detail_rows:
            raise ApiError(
                422,
                "detail_page_size_too_large",
                f"page_size must be at most {get_settings().max_detail_rows} when detail=true.",
            )
        total, items = await service.search(product, company, page, page_size, include_raw, detail)
        return SearchResponse(total_count=total, page=page, page_size=page_size, items=items)

    @app.get(
        "/v1/kr/supplements/{report_no}",
        response_model=VerifyResponse,
        responses={**ERROR_RESPONSES, 404: {"model": ErrorResponse, "description": "No exact report number match."}},
        tags=["supplements"],
        summary="Verify a product report number (품목제조관리번호), exact match",
    )
    async def verify_supplement(
        report_no: str = Path(..., min_length=1, max_length=40, pattern=r"^[0-9A-Za-z._-]+$"),
        include_raw: bool = Query(False, description="Include the unmodified upstream record under `raw`."),
        service: SupplementService = Depends(get_service),
    ) -> VerifyResponse:
        product = await service.get_by_report_no(report_no, include_raw)
        if product is None:
            raise ApiError(404, "report_not_found", f"No product found for report number {report_no}.")
        return VerifyResponse(verified=True, report_no=report_no, product=product)

    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(title=app.title, version=app.version, description=app.description, routes=app.routes)
        schema.setdefault("components", {}).setdefault("securitySchemes", {})["RapidAPIProxySecret"] = {
            "type": "apiKey",
            "in": "header",
            "name": PROXY_SECRET_HEADER,
        }
        schema["security"] = [{"RapidAPIProxySecret": []}]
        schema["paths"]["/health"]["get"]["security"] = []
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi  # type: ignore[method-assign]
    return app


app = create_app()
