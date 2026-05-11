import argparse
import os
from collections import defaultdict

import httpx


API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost/api")

PROFILES = {
    "electro": {
        "name": "Electro/Dance Demo",
        "genres": ["Electro", "Dance", "Pop"],
        "secondaryGenres": ["R&B", "Soul/Funk"],
        "playlistName": "Demo: Электро и танцы",
    },
    "rock": {
        "name": "Rock/Alternative Demo",
        "genres": ["Rock", "Alternative", "Metal"],
        "secondaryGenres": ["Jazz", "Reggae"],
        "playlistName": "Demo: Гитары и альтернатива",
    },
}


def auth_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


def request(client: httpx.Client, method: str, path: str, **kwargs) -> httpx.Response:
    response = client.request(method, f"{API_BASE_URL.rstrip('/')}{path}", **kwargs)
    response.raise_for_status()
    return response


def dev_login(client: httpx.Client) -> tuple[str, int]:
    payload = request(client, "POST", "/users/auth/dev-login").json()
    return payload["accessToken"], int(payload["user"]["id"])


def fetch_tracks(client: httpx.Client) -> list[dict]:
    return request(client, "GET", "/music/tracks", params={"limit": 500}).json()


def group_tracks_by_genre(tracks: list[dict]) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for track in tracks:
        grouped[str(track.get("genre") or "")].append(track)
    return grouped


def pick_tracks(grouped: dict[str, list[dict]], genres: list[str], count_per_genre: int) -> list[dict]:
    picked: list[dict] = []
    seen: set[int] = set()
    for genre in genres:
        for track in grouped.get(genre, [])[:count_per_genre]:
            track_id = int(track["id"])
            if track_id not in seen:
                picked.append(track)
                seen.add(track_id)
    return picked


def add_likes(client: httpx.Client, headers: dict[str, str], tracks: list[dict]) -> None:
    for track in tracks:
        request(client, "POST", f"/users/me/likes/{track['id']}", headers=headers)


def add_history(client: httpx.Client, headers: dict[str, str], tracks: list[dict]) -> None:
    for track in tracks:
        request(client, "POST", "/users/me/history", headers=headers, json={"trackId": track["id"]})


def add_follows(client: httpx.Client, headers: dict[str, str], tracks: list[dict]) -> None:
    seen_artist_ids: set[int] = set()
    for track in tracks:
        artist_id = int(track["artistId"])
        if artist_id in seen_artist_ids:
            continue
        seen_artist_ids.add(artist_id)
        request(client, "POST", f"/users/me/follows/{artist_id}", headers=headers)


def add_playlist(client: httpx.Client, headers: dict[str, str], name: str, tracks: list[dict]) -> None:
    playlist = request(
        client,
        "POST",
        "/users/me/playlists",
        headers=headers,
        json={"name": name, "description": "Demo signals for BeatQuest Wave", "gradient": 7},
    ).json()
    for track in tracks:
        request(client, "POST", f"/users/me/playlists/{playlist['id']}/tracks/{track['id']}", headers=headers)


def seed_profile(client: httpx.Client, profile_name: str) -> None:
    profile = PROFILES[profile_name]
    access_token, user_id = dev_login(client)
    headers = auth_headers(access_token)
    tracks = fetch_tracks(client)
    if not tracks:
        raise RuntimeError("Music catalog is empty. Import Deezer previews before seeding signals.")

    grouped = group_tracks_by_genre(tracks)
    primary = pick_tracks(grouped, profile["genres"], 8)
    secondary = pick_tracks(grouped, profile["secondaryGenres"], 4)
    fallback = [track for track in tracks if track not in primary and track not in secondary][:12]
    liked_tracks = (primary or fallback)[:12]
    history_tracks = (primary[4:] + secondary + fallback)[:24]
    playlist_tracks = (primary + secondary + fallback)[:18]

    add_likes(client, headers, liked_tracks)
    add_history(client, headers, history_tracks)
    add_follows(client, headers, liked_tracks[:8])
    add_playlist(client, headers, profile["playlistName"], playlist_tracks)
    print(
        f"Seeded {profile['name']} for user {user_id}: "
        f"{len(liked_tracks)} likes, {len(history_tracks)} history items, {len(playlist_tracks)} playlist tracks."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed demo user signals for recommendation and Wave demos.")
    parser.add_argument("--profile", choices=sorted(PROFILES), default="electro")
    args = parser.parse_args()

    with httpx.Client(timeout=60.0) as client:
        seed_profile(client, args.profile)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
