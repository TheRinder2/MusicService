from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "BeatQuest Audio Analysis Service"
    port: int = 8003
    allowed_origins: str = "*"
    media_base_url: str = "http://api-gateway"
    max_audio_seconds: int = 30
    analyzer_version: str = "audio-wave-v1"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
