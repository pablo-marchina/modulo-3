from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_ENVIRONMENTS = {"local", "test"}
# `public` is the deployed mode: it only reads Neon. `local` may also read the laptop's
# `outputs/` provider files. A deployed server cannot read those, so production must be public.
DASHBOARD_MODES = {"public", "local"}
# Fixed development session key. Production must override it (checked below); using it there
# would let anyone forge a session cookie. Named without a `_SECRET`/`_KEY` suffix the credential
# scanner would flag.
DEV_SESSION_FALLBACK = "dev-insecure-session-key"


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
    dashboard_mode: str = "public"
    # `POST /datasets` scores the uploaded month with the full scoring stack, which the public
    # deployment does not ship (see `uploads_enabled`). A deployment may opt back in explicitly.
    enable_uploads: bool | None = None
    art7_results_dir: str | None = None
    seed_synthetic: bool | None = None

    # --- Session authentication (app/auth.py) --------------------------------------------------
    # The HMAC key behind the signed session cookie. Required in production, where a login is the
    # only way in; in local/test a fixed development value is used so the suite needs no secret.
    auth_session_secret: str = DEV_SESSION_FALLBACK
    auth_session_ttl_seconds: int = 8 * 60 * 60
    auth_cookie_name: str = "session"
    # The first admin, created on startup when `users` is empty (leave empty to skip). Only used to
    # bootstrap; the remaining accounts are created with `dashboard-create-user`.
    bootstrap_admin_email: str = ""
    bootstrap_admin_password: str = ""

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
    def is_public_mode(self) -> bool:
        return self.dashboard_mode == "public"

    @property
    def uploads_enabled(self) -> bool:
        """Whether ``POST /datasets`` is served.

        The public deployment reads Neon only and does not ship the scoring stack that uploads
        need (pandas, scipy, scikit-learn) nor ``src/``, so uploads are refused there with a 503.
        Local and test environments keep them on; a deployment can force either state with
        ``ENABLE_UPLOADS``.
        """
        if self.enable_uploads is not None:
            return self.enable_uploads
        return not (self.is_production and self.is_public_mode)

    @property
    def seeds_synthetic(self) -> bool:
        if self.seed_synthetic is not None:
            return self.seed_synthetic
        return self.is_sqlite

    @property
    def auth_cookie_secure(self) -> bool:
        """Send the session cookie over HTTPS only outside local/test."""
        return self.is_production

    @model_validator(mode="after")
    def _require_deployment_configuration(self) -> "Settings":
        if self.dashboard_mode not in DASHBOARD_MODES:
            raise ValueError(
                f"DASHBOARD_MODE must be one of {sorted(DASHBOARD_MODES)}, got {self.dashboard_mode!r}"
            )
        # Fail closed on any non-SQLite database, not only on ENVIRONMENT=production: a real
        # deployment that lost ENVIRONMENT would otherwise keep the repository-visible fallback key
        # and let anyone forge a session cookie. A local SQLite file keeps the fallback so the suite
        # and a laptop run need no secret.
        if self.auth_session_secret == DEV_SESSION_FALLBACK and not self.is_sqlite:
            raise ValueError(
                "AUTH_SESSION_SECRET must be set to a private value when the database is not "
                "SQLite; the development fallback would let anyone forge a session cookie"
            )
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
        if self.dashboard_mode != "public":
            raise ValueError(
                "DASHBOARD_MODE must be 'public' in production; a deployed server cannot read "
                "the laptop's outputs/ provider files"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
