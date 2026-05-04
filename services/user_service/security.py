from collections import defaultdict, deque
from datetime import datetime, timedelta
from hashlib import sha256
import hmac
import secrets
from threading import Lock

import jwt
from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from config import settings
from database import get_db
from models import User


# Security helpers cover password checks, JWT creation, refresh cookies, and simple auth throttling.
TOKEN_TYPE_ACCESS = "access"
TOKEN_TYPE_REFRESH = "refresh"
PASSWORD_RESET_URL_PATH = "/reset-password"
TRIVIAL_PASSWORDS = {
    "12345678",
    "123456789",
    "1234567890",
    "demo12345",
    "password",
    "password123",
    "qwerty123",
    "test12345",
    "beatquest",
}

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)

_rate_limit_buckets: dict[str, deque[float]] = defaultdict(deque)
_rate_limit_lock = Lock()


def now_utc() -> datetime:
    return datetime.utcnow()


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)


def hash_token(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


def generate_token_id() -> str:
    return secrets.token_hex(16)


def generate_password_reset_token() -> str:
    return secrets.token_urlsafe(48)


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def validate_password_strength(password: str, *, email: str | None = None, username: str | None = None) -> None:
    normalized = password.strip()
    if len(normalized) < settings.password_min_length:
        raise ValueError(f"Пароль должен быть не короче {settings.password_min_length} символов")
    if normalized.lower() in TRIVIAL_PASSWORDS:
        raise ValueError("Пароль слишком простой")
    if email and email.split("@", 1)[0].lower() in normalized.lower():
        raise ValueError("Пароль не должен содержать ваш email")
    if username and username.lower() in normalized.lower():
        raise ValueError("Пароль не должен содержать ваше имя пользователя")


def create_access_token(user: User, *, session_id: str | None = None) -> tuple[str, datetime]:
    issued_at = now_utc()
    expires_at = issued_at + timedelta(minutes=settings.access_token_ttl_minutes)
    payload = {
        "sub": str(user.id),
        "type": TOKEN_TYPE_ACCESS,
        "jti": generate_token_id(),
        "iat": issued_at,
        "exp": expires_at,
    }
    if session_id is not None:
        payload["sid"] = session_id
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm), expires_at


def create_refresh_token(user: User, *, session_id: str, token_jti: str, expires_at: datetime) -> str:
    issued_at = now_utc()
    payload = {
        "sub": str(user.id),
        "type": TOKEN_TYPE_REFRESH,
        "sid": session_id,
        "jti": token_jti,
        "iat": issued_at,
        "exp": expires_at,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str, *, expected_type: str) -> dict:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Недействительный токен") from exc

    if payload.get("type") != expected_type:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Недействительный токен")
    return payload


# Private API endpoints depend on a short-lived access token only.
def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Токен не передан")

    payload = decode_token(credentials.credentials, expected_type=TOKEN_TYPE_ACCESS)
    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Недействительный токен") from exc
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Пользователь не найден")
    return user


def get_refresh_token_from_request(request: Request) -> str:
    token = request.cookies.get(settings.refresh_cookie_name)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh-токен не передан")
    return token


def set_refresh_cookie(response: Response, refresh_token: str, expires_at: datetime) -> None:
    max_age = max(0, int((expires_at - now_utc()).total_seconds()))
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        max_age=max_age,
        expires=max_age,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_same_site,
        domain=settings.cookie_domain,
        path=settings.cookie_path,
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        domain=settings.cookie_domain,
        path=settings.cookie_path,
        secure=settings.cookie_secure,
        samesite=settings.cookie_same_site,
    )


def set_csrf_cookie(response: Response, csrf_token: str, expires_at: datetime) -> None:
    max_age = max(0, int((expires_at - now_utc()).total_seconds()))
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        max_age=max_age,
        expires=max_age,
        httponly=False,
        secure=settings.cookie_secure,
        samesite=settings.cookie_same_site,
        domain=settings.cookie_domain,
        path=settings.csrf_cookie_path,
    )


def clear_csrf_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        domain=settings.cookie_domain,
        path=settings.csrf_cookie_path,
        secure=settings.cookie_secure,
        samesite=settings.cookie_same_site,
    )


def enforce_csrf(request: Request) -> None:
    cookie_token = request.cookies.get(settings.csrf_cookie_name)
    header_token = request.headers.get(settings.csrf_header_name)
    if not cookie_token or not header_token or not hmac.compare_digest(cookie_token, header_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Проверка CSRF не пройдена")


def build_reset_url(reset_token: str) -> str:
    return f"{settings.app_base_url.rstrip('/')}{PASSWORD_RESET_URL_PATH}?token={reset_token}"


def get_client_ip(request: Request) -> str | None:
    forwarded_for = request.headers.get("x-forwarded-for", "")
    if forwarded_for:
        first_ip = forwarded_for.split(",", 1)[0].strip()
        if first_ip:
            return first_ip
    return request.client.host if request.client else None


def check_rate_limit(scope: str, identifier: str | None) -> None:
    if not identifier:
        return

    now = now_utc().timestamp()
    window_start = now - settings.auth_rate_limit_window_seconds
    key = f"{scope}:{identifier.lower()}"

    with _rate_limit_lock:
        bucket = _rate_limit_buckets[key]
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= settings.auth_rate_limit_max_attempts:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Слишком много запросов, попробуйте позже")
        bucket.append(now)


def reset_rate_limits() -> None:
    with _rate_limit_lock:
        _rate_limit_buckets.clear()
