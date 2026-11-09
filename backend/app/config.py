from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = REPO_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    TZ: str = "Asia/Kolkata"
    PUBLIC_BASE_URL: str = "http://localhost:5173"
    FRONTEND_ORIGIN: str = "http://localhost:5173"
    DATABASE_URL: str = "sqlite:///./dev.db"

    # Gnani Speech APIs
    GNANI_BASE_URL: str = "https://api.vachana.ai"
    GNANI_API_KEY_ID: str = ""
    GNANI_CREDIT_BUDGET_TOTAL: float = 5000.0
    GNANI_CREDIT_RESERVE: float = 500.0
    GNANI_DAILY_CREDIT_CAP: float | None = None
    GNANI_COST_TTS_PER_1K_CHARS: float = 2.70
    GNANI_COST_STT_PER_MIN: float = 0.45
    GNANI_RATE_LIMIT_STT_RPM: int = 50
    GNANI_RATE_LIMIT_TTS_RPM: int = 50
    GNANI_DASHBOARD_BALANCE: float | None = None

    DEMO_MODE: bool = False
    TTS_CACHE_MAX_MB: int = 200

    # WhatsApp Channel
    WHATSAPP_TOKEN: str = ""
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_VERIFY_TOKEN: str = ""
    WHATSAPP_APP_SECRET: str = ""
    GRAPH_API_VERSION: str = "v21.0"

    # Owner & Auth
    OWNER_PASSCODE: str = ""
    OWNER_PHONES: str = ""
    SIGNING_SECRET: str = "dev-secret-change-in-production"

    # LLM (optional fallback, off by default)
    LLM_PROVIDER: str = "none"
    LLM_API_KEY: str = ""

    # Gnani Agent Builder
    GNANI_AGENTS_BASE_URL: str = "https://api.inya.ai/platform"
    GNANI_AGENTS_API_KEY: str = ""
    GNANI_AGENTS_ENV: str = "development"
    GNANI_AGENT_IDS: str = ""
    GNANI_AGENT_WEBHOOK_SECRET: str = ""
    GNANI_AGENT_CALL_CAP: int | None = 20
    CALLS_ENABLED: bool = False
    CALL_ALLOWLIST: str = ""

    @field_validator(
        "GNANI_DAILY_CREDIT_CAP",
        "GNANI_AGENT_CALL_CAP",
        "GNANI_DASHBOARD_BALANCE",
        mode="before",
    )
    @classmethod
    def empty_str_to_none(cls, v: Any) -> Any:
        if isinstance(v, str) and v.strip() == "":
            return None
        return v

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        if v.startswith("postgres://"):
            return v.replace("postgres://", "postgresql://", 1)
        return v

    def get_tz(self) -> Any:
        try:
            return ZoneInfo(self.TZ)
        except Exception:
            if self.TZ in ("Asia/Kolkata", "Asia/Calcutta", "IST"):
                return timezone(timedelta(hours=5, minutes=30))
            return timezone.utc

    def now(self) -> datetime:
        return datetime.now(self.get_tz())


@lru_cache
def get_settings() -> Settings:
    return Settings()
