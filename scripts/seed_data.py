import asyncio
import os

import httpx


API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost/api")
DEMO_EMAIL = os.getenv("DEMO_EMAIL", "demo@beatquest.local")
DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "demo12345")


async def main():
    async with httpx.AsyncClient(timeout=20.0) as client:
        print(f"Checking BeatQuest API at {API_BASE_URL}")

        login_response = await client.post(
            f"{API_BASE_URL}/users/auth/login",
            json={"email": DEMO_EMAIL, "password": DEMO_PASSWORD},
        )
        login_response.raise_for_status()
        token = login_response.json()["accessToken"]
        headers = {"Authorization": f"Bearer {token}"}

        me, home, playlists, recommendations = await asyncio.gather(
            client.get(f"{API_BASE_URL}/users/me", headers=headers),
            client.get(f"{API_BASE_URL}/music/home"),
            client.get(f"{API_BASE_URL}/users/me/playlists", headers=headers),
            client.get(f"{API_BASE_URL}/recommendations/1"),
        )

        for response in (me, home, playlists, recommendations):
            response.raise_for_status()

        playlist_items = playlists.json()
        if not any(item["name"] == "Diploma Demo Mix" for item in playlist_items):
            created = await client.post(
                f"{API_BASE_URL}/users/me/playlists",
                headers=headers,
                json={
                    "name": "Diploma Demo Mix",
                    "description": "Плейлист, созданный seed-скриптом для демонстрации проекта.",
                    "gradient": 9,
                },
            )
            created.raise_for_status()
            playlist_id = created.json()["id"]
            for track_id in [1, 6, 18]:
                response = await client.post(
                    f"{API_BASE_URL}/users/me/playlists/{playlist_id}/tracks/{track_id}",
                    headers=headers,
                )
                response.raise_for_status()
            print("Created playlist 'Diploma Demo Mix'")
        else:
            print("Playlist 'Diploma Demo Mix' already exists")

        print(f"Demo user: {me.json()['displayName']}")
        print(f"Top tracks on home: {len(home.json()['topTracks'])}")
        print(f"Recommendations: {len(recommendations.json()['recommendations'])}")
        print("Seed verification complete")


if __name__ == "__main__":
    asyncio.run(main())
