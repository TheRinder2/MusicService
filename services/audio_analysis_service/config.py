from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "BeatQuest Audio Analysis Service"
    app_env: str = "development"
    port: int = 8003
    allowed_origins: str = "http://localhost,http://127.0.0.1"
    media_base_url: str = "http://api-gateway"
    media_allowed_hosts: str = "api-gateway,minio"
    max_audio_bytes: int = 25 * 1024 * 1024
    max_audio_seconds: int = 30
    analyzer_version: str = "audio-wave-v2"

    @property
    def allowed_origin_list(self) -> list[str]:
        origins = [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]
        if not origins:
            raise ValueError("ALLOWED_ORIGINS must contain at least one origin")
        return origins

    @property
    def media_allowed_host_set(self) -> set[str]:
        return {host.strip().lower() for host in self.media_allowed_hosts.split(",") if host.strip()}

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @model_validator(mode="after")
    def validate_production_settings(self):
        if self.is_production and "*" in self.allowed_origin_list:
            raise ValueError("ALLOWED_ORIGINS cannot contain * in production")
        if not self.media_allowed_host_set:
            raise ValueError("MEDIA_ALLOWED_HOSTS must contain at least one host")
        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
