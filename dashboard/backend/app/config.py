from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_ENVIRONMENTS = {"local", "test"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "dashboard/backend/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "sqlite:///dashboard/backend/dashboard_local.db"
    dashboard_api_key: str = ""
    allowed_origins: str = "http://localhost:3000"
    environment: str = "local"
    art7_results_dir: str | None = None
    seed_synthetic: bool | None = None

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def is_production(self) -> bool:
        return self.environment not in LOCAL_ENVIRONMENTS

    @property
    def seeds_synthetic(self) -> bool:
        if self.seed_synthetic is not None:
            return self.seed_synthetic
        return self.is_sqlite

    @model_validator(mode="after")
    def _require_deployment_configuration(self) -> "Settings":
        if not self.is_production:
            return self
        if not self.database_url or self.is_sqlite:
            raise ValueError(
                "DATABASE_URL must be a non-SQLite URL when ENVIRONMENT is not local or test"
            )
        if not self.dashboard_api_key:
            raise ValueError(
                "DASHBOARD_API_KEY must be set when ENVIRONMENT is not local or test"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
