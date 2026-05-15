import time

import httpx

from config import settings


TRACK_CACHE_TTL_SECONDS = 60
_tracks_cache: list[dict] | None = None
_tracks_cache_expires_at = 0.0


async def get_user_signals(user_id: int) -> dict:
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(
            f"{settings.user_service_url}/internal/users/{user_id}/signals",
            headers={"X-Internal-Service-Token": settings.internal_service_token},
        )
        response.raise_for_status()
        return response.json()


async def get_tracks() -> list[dict]:
    global _tracks_cache, _tracks_cache_expires_at
    now = time.monotonic()
    if _tracks_cache is not None and now < _tracks_cache_expires_at:
        return _tracks_cache

    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(f"{settings.music_service_url}/tracks", params={"limit": 5000})
        response.raise_for_status()
        _tracks_cache = response.json()
        _tracks_cache_expires_at = now + TRACK_CACHE_TTL_SECONDS
        return _tracks_cache


async def verify_access_token(access_token: str) -> int:
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(
            f"{settings.user_service_url}/internal/auth/verify-access-token",
            json={"accessToken": access_token},
            headers={"X-Internal-Service-Token": settings.internal_service_token},
        )
        response.raise_for_status()
        return int(response.json()["userId"])
