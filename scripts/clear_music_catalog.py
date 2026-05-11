import argparse
import os
from urllib.parse import urlparse

import httpx


API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost/api")
ADMIN_TOKEN = os.getenv("MUSIC_ADMIN_TOKEN", os.getenv("ADMIN_TOKEN", "beatquest-admin"))


def media_key(media_url: str | None) -> str | None:
    if not media_url:
        return None
    path = urlparse(media_url).path
    if path.startswith("/media/"):
        return path.removeprefix("/media/")
    return None


def admin_headers() -> dict[str, str]:
    return {"X-Admin-Token": ADMIN_TOKEN}


def request(client: httpx.Client, method: str, path: str, **kwargs) -> httpx.Response:
    response = client.request(method, f"{API_BASE_URL.rstrip('/')}/music{path}", headers=admin_headers(), **kwargs)
    response.raise_for_status()
    return response


def fetch_all_tracks(client: httpx.Client) -> list[dict]:
    tracks: list[dict] = []
    offset = 0
    limit = 100
    while True:
        payload = request(client, "GET", "/admin/tracks", params={"limit": limit, "offset": offset}).json()
        items = payload.get("items", [])
        tracks.extend(items)
        offset += len(items)
        if offset >= payload.get("total", 0) or not items:
            return tracks


def delete_empty_catalog_options(client: httpx.Client) -> None:
    options = request(client, "GET", "/admin/options").json()
    for album in options.get("albums", []):
        if album.get("trackCount") == 0:
            request(client, "DELETE", f"/admin/albums/{album['id']}")
    options = request(client, "GET", "/admin/options").json()
    for artist in options.get("artists", []):
        if artist.get("trackCount") == 0 and artist.get("albumCount") == 0:
            try:
                request(client, "DELETE", f"/admin/artists/{artist['id']}")
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code != 409:
                    raise
    options = request(client, "GET", "/admin/options").json()
    for genre in options.get("genres", []):
        if genre.get("trackCount") == 0:
            request(client, "DELETE", f"/admin/genres/{genre['id']}")


def delete_minio_objects(keys: set[str]) -> None:
    import boto3
    from botocore.client import Config

    endpoint = os.getenv("MINIO_ENDPOINT", "http://localhost:9000")
    bucket = os.getenv("MINIO_BUCKET", "beatquest-media")
    access_key = os.getenv("MINIO_ROOT_USER", "beatquest")
    secret_key = os.getenv("MINIO_ROOT_PASSWORD", "beatquestsecret")
    s3 = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        config=Config(signature_version="s3v4"),
        region_name="us-east-1",
    )
    for key in sorted(keys):
        s3.delete_object(Bucket=bucket, Key=key)


def run_cleanup(confirm: bool, delete_media: bool) -> int:
    if not confirm:
        print("Dry run only. Re-run with --confirm to delete catalog records.")

    with httpx.Client(timeout=60.0) as client:
        tracks = fetch_all_tracks(client)
        media_keys = {key for track in tracks for key in (media_key(track.get("audioUrl")), media_key(track.get("coverUrl"))) if key}
        print(f"Tracks found: {len(tracks)}")
        print(f"Referenced media objects found: {len(media_keys)}")
        if not confirm:
            return 0

        for track in tracks:
            request(client, "DELETE", f"/admin/tracks/{track['id']}")
        delete_empty_catalog_options(client)

    if delete_media and media_keys:
        delete_minio_objects(media_keys)

    print("Catalog cleanup finished.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Clear BeatQuest demo music catalog through admin API.")
    parser.add_argument("--confirm", action="store_true", help="Actually delete tracks and empty catalog entities.")
    parser.add_argument("--delete-media", action="store_true", help="Also delete referenced MinIO objects.")
    args = parser.parse_args()
    return run_cleanup(confirm=args.confirm, delete_media=args.delete_media)


if __name__ == "__main__":
    raise SystemExit(main())
