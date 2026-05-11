from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "BeatQuest Music Service"
    port: int = 8001
    database_url: str
    allowed_origins: str = "*"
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
    user_service_url: str = "http://user-service:8002"
    audio_analysis_service_url: str = "http://audio-analysis-service:8003"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
