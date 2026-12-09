import logging
import os
from dataclasses import dataclass

logger = logging.getLogger(__name__)

DEFAULT_API_HOST = "https://cdn.growthbook.io"
DEFAULT_REFRESH_SECONDS = 300
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


@dataclass(frozen=True)
class Settings:
    growthbook_api_host: str
    growthbook_client_key: str
    growthbook_refresh_seconds: int
    google_api_key: str
    gemini_model: str


def load_settings() -> Settings:
    refresh_raw = os.environ.get("GROWTHBOOK_REFRESH_SECONDS", str(DEFAULT_REFRESH_SECONDS))
    try:
        refresh_seconds = int(refresh_raw)
    except ValueError:
        logger.warning(
            "GROWTHBOOK_REFRESH_SECONDS=%s no es un entero; se usa %s",
            refresh_raw,
            DEFAULT_REFRESH_SECONDS,
        )
        refresh_seconds = DEFAULT_REFRESH_SECONDS
    if refresh_seconds <= 0:
        logger.warning(
            "GROWTHBOOK_REFRESH_SECONDS debe ser mayor que cero; se usa %s",
            DEFAULT_REFRESH_SECONDS,
        )
        refresh_seconds = DEFAULT_REFRESH_SECONDS

    return Settings(
        growthbook_api_host=os.environ.get("GROWTHBOOK_API_HOST", DEFAULT_API_HOST).strip()
        or DEFAULT_API_HOST,
        growthbook_client_key=os.environ.get("GROWTHBOOK_CLIENT_KEY", "").strip(),
        growthbook_refresh_seconds=refresh_seconds,
        google_api_key=os.environ.get("GOOGLE_API_KEY", "").strip(),
        gemini_model=os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip()
        or DEFAULT_GEMINI_MODEL,
    )
