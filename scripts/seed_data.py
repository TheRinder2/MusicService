import httpx
import asyncio
import random
import os
import sys

# URL конфигурация - используем переменные окружения
# Для локального запуска (через API Gateway): MUSIC_URL=http://localhost/api/music USER_URL=http://localhost/api/users
# Для docker (прямой доступ к сервисам): MUSIC_URL=http://music-service:8001 USER_URL=http://user-service:8002
MUSIC_URL = os.getenv("MUSIC_URL")
USER_URL = os.getenv("USER_URL")

print(f"📍 Music Service: {MUSIC_URL}")
print(f"📍 User Service: {USER_URL}")

GENRES = ["Synthwave", "Jazz", "Lo-fi", "Techno", "Classical", "Rock"]
TRACKS_COUNT = 50
USERS_COUNT = 5

async def seed():
    async with httpx.AsyncClient() as client:
        print("🌱 Seeding Tracks...")
        track_ids = []
        for i in range(TRACKS_COUNT):
            track_data = {
                "title": f"Track {i+1}",
                "artist": f"Artist {random.randint(1, 10)}",
                "genre": random.choice(GENRES),
                "danceability": random.uniform(0, 1),
                "energy": random.uniform(0, 1),
                "tempo": random.uniform(60, 180),
                "valence": random.uniform(0, 1),
                "acousticness": random.uniform(0, 1)
            }
            try:
                resp = await client.post(f"{MUSIC_URL}/tracks/", json=track_data)
                resp.raise_for_status()
                track_ids.append(resp.json()["id"])
            except Exception as e:
                print(f"Failed to add track {i}: {e}")

        print(f"✅ Added {len(track_ids)} tracks.")

        print("🌱 Seeding Users...")
        user_ids = []
        for i in range(USERS_COUNT):
            user_data = {
                "username": f"user_{i+1}",
                "email": f"user{i+1}@example.com"
            }
            try:
                resp = await client.post(f"{USER_URL}/", json=user_data)
                resp.raise_for_status()
                user_ids.append(resp.json()["id"])
            except Exception as e:
                print(f"Failed to add user {i}: {e}")

        print(f"✅ Added {len(user_ids)} users.")

        print("🌱 Seeding Interactions...")
        for user_id in user_ids:
            # Each user likes 5 random tracks
            liked_tracks = random.sample(track_ids, 5)
            for t_id in liked_tracks:
                interaction_data = {
                    "track_id": t_id,
                    "rating": 5
                }
                await client.post(f"{USER_URL}/{user_id}/interactions/", json=interaction_data)
        
        print("✅ Seeding complete!")

if __name__ == "__main__":
    asyncio.run(seed())
