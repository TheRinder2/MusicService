import argparse
import os

import httpx

import clear_music_catalog


API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost/api")


def clear_user_signals() -> dict:
    with httpx.Client(timeout=60.0) as client:
        response = client.post(f"{API_BASE_URL.rstrip('/')}/users/internal/demo/reset-music-signals")
        response.raise_for_status()
        return response.json()


def main() -> int:
    parser = argparse.ArgumentParser(description="Reset BeatQuest local demo music catalog and related user signals.")
    parser.add_argument("--confirm", action="store_true", help="Actually delete data. Required for any mutation.")
    parser.add_argument("--delete-media", action="store_true", help="Also delete referenced MinIO objects.")
    parser.add_argument("--clear-user-signals", action="store_true", help="Clear likes, history, follows, playlists and interactions.")
    args = parser.parse_args()

    if not args.confirm:
        print("Dry run only. Re-run with --confirm to reset demo data.")
        return clear_music_catalog.run_cleanup(confirm=False, delete_media=False)

    clear_music_catalog.run_cleanup(confirm=True, delete_media=args.delete_media)

    if args.clear_user_signals:
        payload = clear_user_signals()
        print(f"User music signals cleared: {payload}")
    else:
        print("User music signals were not cleared. Add --clear-user-signals for a clean recommendation demo.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
