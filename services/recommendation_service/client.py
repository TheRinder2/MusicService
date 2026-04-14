import httpx
import os
from typing import List, Dict
import asyncio

USER_SERVICE_URL = os.getenv("USER_SERVICE_URL")
MUSIC_SERVICE_URL = os.getenv("MUSIC_SERVICE_URL")

async def get_user_interactions(user_id: int) -> List[Dict]:
    max_retries = 3
    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{USER_SERVICE_URL}/users/{user_id}/interactions/")
                response.raise_for_status()
                return response.json()
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            await asyncio.sleep(2 ** attempt)  # Exponential backoff

async def get_all_tracks() -> List[Dict]:
    max_retries = 3
    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{MUSIC_SERVICE_URL}/tracks/")
                response.raise_for_status()
                return response.json()
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            await asyncio.sleep(2 ** attempt)  # Exponential backoff

async def get_track(track_id: int) -> Dict:
    max_retries = 3
    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{MUSIC_SERVICE_URL}/tracks/{track_id}")
                response.raise_for_status()
                return response.json()
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            await asyncio.sleep(2 ** attempt)  # Exponential backoff
