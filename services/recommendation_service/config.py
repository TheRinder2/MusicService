from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "BeatQuest Recommendation Service"
    app_env: str = "development"
    allowed_origins: str = "http://localhost,http://127.0.0.1"
    user_service_url: str = "http://user-service:8002"
    music_service_url: str = "http://music-service:8001"
    internal_service_token: str = "beatquest-dev-internal-token"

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
