from pydantic_settings import BaseSettings, SettingsConfigDict


# Runtime configuration for the whole user-service, including auth/session defaults.
class Settings(BaseSettings):
    app_name: str = "BeatQuest User Service"
    port: int = 8002
    database_url: str
    allowed_origins: str = "*"
    jwt_secret: str = "beatquest-dev-secret"
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 30
    reset_token_ttl_minutes: int = 30
    password_min_length: int = 8
    auth_rate_limit_window_seconds: int = 60
    auth_rate_limit_max_attempts: int = 5
    auth_debug_enabled: bool = False
    refresh_cookie_name: str = "beatquest_refresh_token"
    csrf_cookie_name: str = "beatquest_csrf_token"
    csrf_header_name: str = "X-CSRF-Token"
    cookie_secure: bool = False
    cookie_domain: str | None = None
    cookie_path: str = "/api/users"
    csrf_cookie_path: str = "/"
    cookie_same_site: str = "lax"
    app_base_url: str = "http://localhost"
    mail_enabled: bool = True
    mail_host: str = "mailpit"
    mail_port: int = 1025
    mail_username: str | None = None
    mail_password: str | None = None
    mail_use_tls: bool = False
    mail_use_ssl: bool = False
    mail_from_email: str = "no-reply@beatquest.local"
    mail_from_name: str = "BeatQuest"
    mail_timeout_seconds: int = 10
    demo_email: str = "demo@beatquest.local"
    demo_password: str = "demo12345"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
