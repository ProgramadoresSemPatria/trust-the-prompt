from functools import lru_cache

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_JWT_SECRET = "dev-secret-change-me-in-production-min-32-chars"


class Settings(BaseSettings):
    """Configurações centralizadas do Backend Trust the Prompt carregadas via .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Trust the Prompt API"
    app_env: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"

    cors_origins: list[str] = ["http://localhost:3000"]
    public_site_url: str = ""
    next_public_site_url: str = ""

    database_url: str = "sqlite:///./trust_the_prompt_dev.db"

    jwt_secret_key: str = DEFAULT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 180
    jwt_refresh_token_expire_days: int = 7

    terms_policy_version: str = "1.0"
    privacy_policy_version: str = "1.0"
    ai_processing_policy_version: str = "1.0"

    captcha_enabled: bool = False
    captcha_secret_key: str = ""
    captcha_verify_url: str = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
    captcha_timeout_seconds: float = 5.0

    certificate_notifications_enabled: bool = True
    smtp_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_use_tls: bool = True
    smtp_timeout_seconds: float = 10.0

    certificate_private_key_pem: str = ""

    didit_enabled: bool = False
    didit_api_key: str = ""
    didit_workflow_id: str = ""
    didit_webhook_secret: str = ""
    didit_api_url: str = "https://verification.didit.me"
    didit_callback_url: str = ""
    didit_timeout_seconds: float = 10.0
    kyc_required: bool = False

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Garante o uso do driver psycopg (v3) quando uma URL Postgres padrão é fornecida."""
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return value.replace("postgres://", "postgresql+psycopg://", 1)
            if value.startswith("postgresql://"):
                return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @model_validator(mode="after")
    def refuse_default_secret_outside_dev(self):
        if self.app_env != "development":
            if self.jwt_secret_key == DEFAULT_JWT_SECRET or len(self.jwt_secret_key) < 32:
                raise ValueError("JWT_SECRET_KEY precisa ser definido em produção, com ao menos 32 caracteres.")
        return self

    @model_validator(mode="after")
    def require_captcha_secret_when_enabled(self):
        if self.captcha_enabled and not self.captcha_secret_key.strip():
            raise ValueError("CAPTCHA_SECRET_KEY precisa ser definido quando CAPTCHA_ENABLED=true.")
        return self

    @model_validator(mode="after")
    def require_smtp_config_when_enabled(self):
        if self.smtp_enabled:
            if not self.smtp_host.strip() or not self.smtp_from_email.strip():
                raise ValueError("SMTP_HOST e SMTP_FROM_EMAIL precisam ser definidos quando SMTP_ENABLED=true.")
        return self

    @model_validator(mode="after")
    def require_didit_config_when_enabled(self):
        if self.didit_enabled:
            if not (self.didit_api_key.strip() and self.didit_workflow_id.strip() and self.didit_webhook_secret.strip()):
                raise ValueError(
                    "DIDIT_API_KEY, DIDIT_WORKFLOW_ID e DIDIT_WEBHOOK_SECRET precisam ser definidos quando DIDIT_ENABLED=true."
                )
        return self

    @model_validator(mode="after")
    def require_didit_when_kyc_required(self):
        if self.kyc_required and not self.didit_enabled:
            raise ValueError("DIDIT_ENABLED precisa ser true quando KYC_REQUIRED=true.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
