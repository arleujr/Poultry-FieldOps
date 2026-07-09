from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Poultry FieldOps"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    port: int = 8000
    secret_key: str = Field(default="local-development-secret-change-me", min_length=24)
    access_token_minutes: int = 30
    refresh_token_days: int = 7
    database_url: str = "postgresql+asyncpg://fieldops:fieldops@postgres:5432/fieldops"
    cors_origins: str = "http://localhost:5173"
    log_level: str = "INFO"
    local_timezone: str = "America/Sao_Paulo"

    storage_provider: str = "s3"
    storage_endpoint_url: str = "http://minio:9000"
    storage_public_endpoint_url: str = "http://localhost:9000"
    storage_access_key: str = "fieldops"
    storage_secret_key: str = "fieldops-local-secret"
    storage_bucket: str = "fieldops-media"
    storage_region: str = "us-east-1"
    max_upload_bytes: int = 10 * 1024 * 1024

    whatsapp_provider: str = "fake"
    whatsapp_verify_token: str = "local-verify-token"
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_business_account_id: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_api_version: str = "v23.0"

    language_model_provider: str = "fake"
    language_model_api_key: str = ""
    language_model_base_url: str = ""
    language_model_model: str = ""
    language_model_timeout_seconds: float = 30.0
    transcription_provider: str = "fake"
    transcription_api_key: str = ""
    transcription_base_url: str = ""
    transcription_model: str = ""
    transcription_timeout_seconds: float = 60.0

    push_provider: str = "fake"
    vapid_private_key: str = ""
    vapid_public_key: str = ""
    vapid_subject: str = "mailto:admin@example.com"

    outbox_poll_seconds: float = 1.0
    outbox_max_attempts: int = 8
    conversation_expiration_minutes: int = 30

    digest_scheduler_enabled: bool = True
    digest_scheduler_check_seconds: float = 60.0
    digest_morning_hour: int = Field(default=8, ge=0, le=23)
    digest_midday_hour: int = Field(default=12, ge=0, le=23)
    digest_evening_hour: int = Field(default=18, ge=0, le=23)
    digest_weekly_weekday: int = Field(default=0, ge=0, le=6)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
