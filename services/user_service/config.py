from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# Runtime configuration for the whole user-service, including auth/session defaults.
class Settings(BaseSettings):
    app_name: str = "BeatQuest User Service"
    app_env: str = "development"
    port: int = 8002
    database_url: str
    allowed_origins: str = "http://localhost,http://127.0.0.1"
    jwt_secret: str = "beatquest-dev-secret"
    jwt_algorithm: str = "HS256"
    internal_service_token: str = "beatquest-dev-internal-token"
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
