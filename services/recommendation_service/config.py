from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "BeatQuest Recommendation Service"
    allowed_origins: str = "*"
    user_service_url: str = "http://user-service:8002"
    music_service_url: str = "http://music-service:8001"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
