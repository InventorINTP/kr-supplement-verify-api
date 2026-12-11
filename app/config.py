from __future__ import annotations

from functools import lru_cache
from urllib.parse import unquote

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from environment variables (or a local .env file).

    Secrets are never hard-coded; they are only ever read from the environment.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # data.go.kr service key (either the "Encoding" or the "Decoding" key from the portal works).
    data_go_kr_service_key: SecretStr | None = None

    # Shared secret that the RapidAPI gateway injects as X-RapidAPI-Proxy-Secret.
    rapidapi_proxy_secret: SecretStr | None = None
    # Fail closed: if True and no secret is configured, protected endpoints return 503.
    # Set to false ONLY for local development.
    require_proxy_secret: bool = True

    # Upstream (data.go.kr 15056760), verified against the live service on 2026-12-12:
    #   getHtfsList01  (건강기능식품 목록조회)   -> accepts Prduct / Entrps (substring); 4 fields
    #   getHtfsItem01  (건강기능식품 상세정보조회) -> accepts STTEMNT_NO (exact match); 11 fields
    # getHtfsItem01 silently ignores Prduct / Entrps (returns all 46,807 rows), so it must
    # never be used for search; getHtfsList01 ignores STTEMNT_NO, so it must never be used
    # for single-record verification.
    htfs_base_url: str = "https://apis.data.go.kr/1471000/HtfsInfoService03"
    htfs_list_operation: str = "getHtfsList01"
    htfs_detail_operation: str = "getHtfsItem01"

    upstream_timeout_seconds: float = 10.0
    upstream_retries: int = 1
    # How many detail lookups one search may fan out to when detail=true, and how parallel.
    max_detail_rows: int = 20
    detail_concurrency: int = 5

    def service_key_value(self) -> str | None:
        """Return the raw (URL-decoded) service key, or None if not configured."""
        if self.data_go_kr_service_key is None:
            return None
        key = self.data_go_kr_service_key.get_secret_value().strip()
        if not key:
            return None
        # The portal shows a URL-encoded key; httpx encodes query params itself, so decode first
        # to avoid double-encoding (%2B -> %252B).
        return unquote(key) if "%" in key else key

    def proxy_secret_value(self) -> str | None:
        if self.rapidapi_proxy_secret is None:
            return None
        value = self.rapidapi_proxy_secret.get_secret_value()
        return value or None


@lru_cache
def get_settings() -> Settings:
    return Settings()
