from __future__ import annotations

import hmac

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from .config import get_settings

PROXY_SECRET_HEADER = "X-RapidAPI-Proxy-Secret"
# Health checks (Render) and API docs stay public; every other path requires the gateway secret.
EXEMPT_PATHS = frozenset({"/health", "/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"})


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


class ProxySecretMiddleware(BaseHTTPMiddleware):
    """Rejects requests that did not come through the RapidAPI gateway."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.url.path in EXEMPT_PATHS:
            return await call_next(request)

        settings = get_settings()
        expected = settings.proxy_secret_value()
        if not expected:
            if settings.require_proxy_secret:
                return _error(503, "gateway_secret_not_configured", "RAPIDAPI_PROXY_SECRET is not configured.")
            return await call_next(request)  # explicit local-dev opt-out

        provided = request.headers.get(PROXY_SECRET_HEADER, "")
        if not hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8")):
            return _error(401, "invalid_gateway_secret", f"Missing or invalid {PROXY_SECRET_HEADER} header.")
        return await call_next(request)
