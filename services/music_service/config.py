from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "BeatQuest Music Service"
    app_env: str = "development"
    port: int = 8001
    database_url: str
    allowed_origins: str = "http://localhost,http://127.0.0.1"
    public_media_base_url: str = "/media"
    minio_endpoint: str = "http://minio:9000"
    minio_access_key: str = "beatquest"
    minio_secret_key: str = "beatquestsecret"
    minio_bucket: str = "beatquest-media"
    minio_secure: bool = False
    media_version: str = "2"
    admin_token: str = "beatquest-admin"
    jwt_secret: str = "beatquest-dev-secret"
    jwt_algorithm: str = "HS256"
    internal_service_token: str = "beatquest-dev-internal-token"
    user_service_url: str = "http://user-service:8002"
    audio_analysis_service_url: str = "http://audio-analysis-service:8003"

    @property
    def allowed_origin_list(self) -> list[str]:
        origins = [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]
        if not origins:
            raise ValueError("ALLOWED_ORIGINS must contain at least one origin")
        return origins

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @model_validator(mode="after")
    def validate_production_secrets(self):
        if self.is_production:
            if not self.admin_token or self.admin_token == "beatquest-admin":
                raise ValueError("MUSIC_ADMIN_TOKEN must be set to a production secret")
            if not self.jwt_secret or self.jwt_secret == "beatquest-dev-secret":
                raise ValueError("JWT_SECRET must be set to a production secret")
            if not self.internal_service_token or self.internal_service_token == "beatquest-dev-internal-token":
                raise ValueError("INTERNAL_SERVICE_TOKEN must be set to a production secret")
            if "*" in self.allowed_origin_list:
                raise ValueError("ALLOWED_ORIGINS cannot contain * in production")
        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
