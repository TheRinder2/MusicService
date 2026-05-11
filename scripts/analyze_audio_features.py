import argparse
import os

import httpx


API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost/api")
ADMIN_TOKEN = os.getenv("MUSIC_ADMIN_TOKEN", os.getenv("ADMIN_TOKEN", "beatquest-admin"))


def admin_headers() -> dict[str, str]:
    return {"X-Admin-Token": ADMIN_TOKEN}


def fetch_admin_tracks(client: httpx.Client) -> list[dict]:
    tracks: list[dict] = []
    offset = 0
    limit = 100
    while True:
        response = client.get(
            f"{API_BASE_URL.rstrip('/')}/music/admin/tracks",
            headers=admin_headers(),
            params={"limit": limit, "offset": offset},
        )
        response.raise_for_status()
        payload = response.json()
        items = payload.get("items", [])
        tracks.extend(items)
        offset += len(items)
        if offset >= payload.get("total", 0) or not items:
            return tracks


def analyze_track(client: httpx.Client, track_id: int, force: bool) -> tuple[bool, str]:
    response = client.post(
        f"{API_BASE_URL.rstrip('/')}/music/admin/tracks/{track_id}/analyze-audio",
        headers=admin_headers(),
        params={"force": str(force).lower()},
        timeout=120.0,
    )
    if response.is_success:
        payload = response.json()
        return True, (
            f"track {track_id}: calm={payload['calmScore']:.2f} "
            f"energetic={payload['energeticScore']:.2f} focus={payload['focusScore']:.2f}"
        )
    try:
        detail = response.json().get("detail", response.text)
    except ValueError:
        detail = response.text
    return False, f"track {track_id}: {response.status_code} {detail}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze BeatQuest audio features through music admin API.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--all", action="store_true", help="Analyze all catalog tracks.")
    target.add_argument("--track-id", type=int, help="Analyze one track by id.")
    parser.add_argument("--force", action="store_true", help="Recalculate existing features.")
    args = parser.parse_args()

    with httpx.Client(timeout=120.0) as client:
        track_ids = [args.track_id]
        if args.all:
            track_ids = [track["id"] for track in fetch_admin_tracks(client)]

        success_count = 0
        failure_count = 0
        for index, track_id in enumerate(track_ids, start=1):
            ok, message = analyze_track(client, int(track_id), force=args.force)
            print(f"{index}/{len(track_ids)} {message}")
            if ok:
                success_count += 1
            else:
                failure_count += 1

    print(f"Audio analysis finished. Success: {success_count}. Failed: {failure_count}.")
    return 0 if failure_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
