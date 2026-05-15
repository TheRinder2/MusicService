import os

import httpx


API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost/api")
ADMIN_TOKEN = os.getenv("MUSIC_ADMIN_TOKEN", os.getenv("ADMIN_TOKEN", "beatquest-admin"))


def admin_headers() -> dict[str, str]:
    return {"X-Admin-Token": ADMIN_TOKEN}


def main() -> int:
    with httpx.Client(timeout=60.0) as client:
        overview = client.get(
            f"{API_BASE_URL.rstrip('/')}/music/admin/audio-analysis/overview",
            headers=admin_headers(),
        )
        overview.raise_for_status()
        tracks_response = client.get(f"{API_BASE_URL.rstrip('/')}/music/tracks", params={"limit": 500})
        tracks_response.raise_for_status()

    tracks = [track for track in tracks_response.json() if track.get("audioFeatures")]
    print(f"Overview: {overview.json()}")
    if not tracks:
        print("No analyzed tracks found.")
        return 0

    def score(track: dict, field: str) -> float:
        return float(track["audioFeatures"][field])

    print("\nMost energetic:")
    for track in sorted(tracks, key=lambda item: score(item, "energeticScore"), reverse=True)[:10]:
        print(f"{score(track, 'energeticScore'):.2f} {track['artist']} - {track['title']} [{track['genre']}]")

    print("\nCalmest:")
    for track in sorted(tracks, key=lambda item: score(item, "calmScore"), reverse=True)[:10]:
        print(f"{score(track, 'calmScore'):.2f} {track['artist']} - {track['title']} [{track['genre']}]")

    print("\nBest focus candidates:")
    for track in sorted(tracks, key=lambda item: score(item, "focusScore"), reverse=True)[:10]:
        print(f"{score(track, 'focusScore'):.2f} {track['artist']} - {track['title']} [{track['genre']}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
