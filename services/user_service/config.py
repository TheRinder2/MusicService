from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "BeatQuest User Service"
    port: int = 8002
    database_url: str
    allowed_origins: str = "*"
    jwt_secret: str = "beatquest-dev-secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7
    demo_email: str = "demo@beatquest.local"
    demo_password: str = "demo12345"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )


settings = Settings()
