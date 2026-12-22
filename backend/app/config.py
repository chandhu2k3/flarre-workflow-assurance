from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Runtime configuration. Secrets come from the environment or a local .env file."""

    app_name: str = "Flarre Workflow Assurance"
    app_version: str = "0.1.0"
    app_env: str = "development"
    web_console_url: str = "https://flarre-workflow-assurance.vercel.app"
    database_url: str = "postgresql+psycopg://flarre:flarre@127.0.0.1:5433/flarre_assurance"
    test_database_url: str = "postgresql+psycopg://flarre:flarre@127.0.0.1:5433/flarre_assurance_test"
    db_pool_size: int = Field(default=3, ge=1, le=20)
    db_max_overflow: int = Field(default=5, ge=0, le=20)

    demo_api_token: str = "flarre-demo-2026"
    default_tenant_slug: str = "flarre-demo"
    default_tenant_name: str = "Flarre Demo Insurer"

    semantic_evaluator_mode: str = "auto"  # auto | llm | heuristic
    llm_api_key: SecretStr | None = None
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 25.0
    semantic_confidence_threshold: float = Field(default=0.75, ge=0.0, le=1.0)

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("database_url", "test_database_url", mode="after")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Accept managed-Postgres URLs from Neon/Supabase/Vercel and use the psycopg 3 driver."""
        url = value.strip().strip('"').strip("'")
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_api_key and self.llm_api_key.get_secret_value().strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
