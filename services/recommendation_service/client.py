import httpx

from config import settings


async def get_user_signals(user_id: int) -> dict:
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(f"{settings.user_service_url}/internal/users/{user_id}/signals")
        response.raise_for_status()
        return response.json()


async def get_tracks() -> list[dict]:
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(f"{settings.music_service_url}/tracks", params={"limit": 200})
        response.raise_for_status()
        return response.json()


async def verify_access_token(access_token: str) -> int:
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(
            f"{settings.user_service_url}/internal/auth/verify-access-token",
            json={"accessToken": access_token},
        )
        response.raise_for_status()
        return int(response.json()["userId"])
