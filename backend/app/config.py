from __future__ import annotations

from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "dev-insecure-secret-do-not-use-in-production"
_PLACEHOLDER_MARKERS = ("change", "placeholder", "dev-insecure", "example", "your-", "secret-here", "todo", "xxxx")


class ConfigError(RuntimeError):
    pass


class Settings(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=False, extra="ignore")

    app_env: str = "development"
    port: int = 8080
    database_url: str = "postgres://roadeye:roadeye@localhost:5432/roadeye"
    ai_service_url: str = "http://localhost:8000"
    ai_timeout: float = Field(60.0, gt=0)
    upload_dir: str = "./uploads"
    max_upload_bytes: int = Field(10 * 1024 * 1024, gt=0)
    jwt_secret: str = DEV_JWT_SECRET
    jwt_ttl_hours: float = Field(24.0, gt=0)
    cors_allowed_origins: str = "http://localhost:5173,http://localhost:3000"
    seed_demo_data: bool = False
    demo_user_email: str = "demo@roadeye.local"
    demo_user_password: str = "roadeye-demo"
    map_default_lat: float = 37.95
    map_default_lng: float = 58.38
    map_default_zoom: int = 12
    default_confidence: float = Field(0.25, ge=0.05, le=0.95)
    log_level: str = "INFO"

    @field_validator("app_env")
    @classmethod
    def _env(cls, v: str) -> str:
        return v.strip().lower() or "development"

    @property
    def is_production(self) -> bool:
        return self.app_env in ("production", "prod")

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_allowed_origins.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        return Path(self.upload_dir).expanduser().resolve()

    def validate_runtime(self) -> None:
        """Refuse to run in production with a weak or placeholder JWT secret."""
        if not self.is_production:
            return
        secret = self.jwt_secret
        low = secret.lower()
        if len(secret) < 32 or any(m in low for m in _PLACEHOLDER_MARKERS):
            raise ConfigError(
                "JWT_SECRET is missing, too short (<32 chars) or a placeholder; refusing to start with APP_ENV=production. "
                "Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )


def get_settings() -> Settings:
    return Settings()
