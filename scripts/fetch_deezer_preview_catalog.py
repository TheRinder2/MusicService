import argparse
import json
import mimetypes
import os
import re
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx


DEEZER_API_BASE = "https://api.deezer.com"
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost/api")
ADMIN_TOKEN = os.getenv("MUSIC_ADMIN_TOKEN", os.getenv("ADMIN_TOKEN", "beatquest-admin"))
DEFAULT_OUTPUT_ROOT = Path("test_data/import/deezer_preview_catalog")
GENRE_BUCKETS = [
    {"name": "Pop", "deezerId": 132, "search": "pop", "gradient": 1},
    {"name": "Rap/Hip Hop", "deezerId": 116, "search": "rap hip hop", "gradient": 2},
    {"name": "Rock", "deezerId": 152, "search": "rock", "gradient": 3},
    {"name": "Dance", "deezerId": 113, "search": "dance", "gradient": 4},
    {"name": "R&B", "deezerId": 165, "search": "rnb", "gradient": 5},
    {"name": "Alternative", "deezerId": 85, "search": "alternative", "gradient": 6},
    {"name": "Electro", "deezerId": 106, "search": "electro", "gradient": 7},
    {"name": "Jazz", "deezerId": 129, "search": "jazz", "gradient": 8},
    {"name": "Classical", "deezerId": 98, "search": "classical", "gradient": 9},
    {"name": "Metal", "deezerId": 464, "search": "metal", "gradient": 10},
    {"name": "Reggae", "deezerId": 144, "search": "reggae", "gradient": 11},
    {"name": "Soul/Funk", "deezerId": 169, "search": "soul funk", "gradient": 0},
]


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:80] or "deezer-track"


def compact_text(value: object, fallback: str) -> str:
    text = str(value or fallback).strip()
    return re.sub(r"\s+", " ", text) or fallback


def detect_mime_type(path: Path) -> str:
    mime_type, _ = mimetypes.guess_type(path.name)
    return mime_type or "application/octet-stream"


def request_json(client: httpx.Client, url: str, **kwargs) -> dict:
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            response = client.get(url, **kwargs)
            response.raise_for_status()
            payload = response.json()
            if isinstance(payload, dict) and "error" in payload:
                raise RuntimeError(str(payload["error"]))
            return payload
        except Exception as exc:
            last_error = exc
            time.sleep(0.8 * (attempt + 1))
    raise RuntimeError(f"Could not fetch {url}: {last_error}")


def download_file(client: httpx.Client, url: str, target: Path) -> None:
    if target.exists() and target.stat().st_size > 0:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary_target = target.with_suffix(target.suffix + ".part")
    with client.stream("GET", url, follow_redirects=True) as response:
        response.raise_for_status()
        with temporary_target.open("wb") as handle:
            for chunk in response.iter_bytes():
                handle.write(chunk)
    temporary_target.replace(target)


def extension_from_url(url: str, fallback: str) -> str:
    suffix = Path(urlparse(url).path).suffix.lower()
    if suffix and len(suffix) <= 6:
        return suffix
    return fallback


def normalize_track(raw_track: dict, genre: dict) -> dict | None:
    preview_url = raw_track.get("preview")
    if not preview_url:
        return None

    artist = raw_track.get("artist") or {}
    album = raw_track.get("album") or {}
    track_id = raw_track.get("id")
    if not track_id:
        return None

    title = compact_text(raw_track.get("title_short") or raw_track.get("title"), f"Track {track_id}")
    artist_name = compact_text(artist.get("name"), "Deezer Artist")
    album_title = compact_text(album.get("title"), f"Deezer Previews: {genre['name']}")
    release_date = str(raw_track.get("release_date") or raw_track.get("time_add") or "")
    year = int(release_date[:4]) if release_date[:4].isdigit() else 2026
    cover_url = album.get("cover_big") or album.get("cover_medium") or album.get("cover")
    file_stem = f"{track_id}-{slugify(artist_name)}-{slugify(title)}"

    return {
        "deezerTrackId": int(track_id),
        "title": title,
        "artistName": artist_name,
        "artistId": artist.get("id"),
        "albumTitle": album_title,
        "albumId": album.get("id"),
        "genreName": genre["name"],
        "year": year,
        "gradient": int(genre["gradient"]),
        "durationSec": int(raw_track.get("duration") or 0),
        "rank": int(raw_track.get("rank") or 0),
        "explicit": bool(raw_track.get("explicit_lyrics")),
        "previewUrl": preview_url,
        "coverUrl": cover_url,
        "sourceUrl": raw_track.get("link") or f"https://www.deezer.com/track/{track_id}",
        "audioFile": f"audio/{file_stem}.mp3",
        "coverFile": f"covers/{file_stem}{extension_from_url(str(cover_url or ''), '.jpg')}",
    }


def fetch_chart_tracks(client: httpx.Client, genre: dict, limit: int) -> list[dict]:
    payload = request_json(
        client,
        f"{DEEZER_API_BASE}/chart/{genre['deezerId']}/tracks",
        params={"limit": min(100, max(1, limit))},
        timeout=30.0,
    )
    return payload.get("data", [])


def fetch_search_tracks(client: httpx.Client, genre: dict, limit: int, start_index: int) -> list[dict]:
    payload = request_json(
        client,
        f"{DEEZER_API_BASE}/search",
        params={"q": genre["search"], "limit": min(100, max(1, limit)), "index": start_index},
        timeout=30.0,
    )
    return payload.get("data", [])


def track_identity(track: dict) -> tuple[str, str]:
    return (str(track.get("artistName") or "").casefold(), str(track.get("title") or "").casefold())


def collect_tracks(
    client: httpx.Client,
    target_count: int,
    excluded_deezer_ids: set[int] | None = None,
    excluded_artist_titles: set[tuple[str, str]] | None = None,
) -> list[dict]:
    per_genre_target = max(1, (target_count + len(GENRE_BUCKETS) - 1) // len(GENRE_BUCKETS))
    collected: list[dict] = []
    genre_counts: dict[str, int] = {genre["name"]: 0 for genre in GENRE_BUCKETS}
    seen_deezer_ids: set[int] = set(excluded_deezer_ids or set())
    seen_artist_titles: set[tuple[str, str]] = set(excluded_artist_titles or set())
    duplicate_skip_count = 0
    duplicate_examples: list[str] = []

    def add_candidates(candidates: list[dict], genre: dict, genre_limit: int | None) -> int:
        nonlocal duplicate_skip_count
        before = len(collected)
        for raw_track in candidates:
            if genre_limit is not None and genre_counts[genre["name"]] >= genre_limit:
                break
            item = normalize_track(raw_track, genre)
            if item is None:
                continue
            key = track_identity(item)
            if item["deezerTrackId"] in seen_deezer_ids or key in seen_artist_titles:
                duplicate_skip_count += 1
                if len(duplicate_examples) < 8:
                    duplicate_examples.append(f"{item['artistName']} - {item['title']}")
                continue
            seen_deezer_ids.add(item["deezerTrackId"])
            seen_artist_titles.add(key)
            collected.append(item)
            genre_counts[genre["name"]] += 1
            if len(collected) >= target_count:
                break
        return len(collected) - before

    for genre in GENRE_BUCKETS:
        if len(collected) >= target_count:
            break
        add_candidates(fetch_chart_tracks(client, genre, per_genre_target * 4), genre, per_genre_target)

    search_offset = 0
    while len(collected) < target_count and search_offset < 300:
        made_progress = False
        for genre in GENRE_BUCKETS:
            if len(collected) >= target_count:
                break
            genre_limit = per_genre_target if genre_counts[genre["name"]] < per_genre_target else None
            if genre_limit is None and all(count >= per_genre_target for count in genre_counts.values()):
                genre_limit = target_count
            elif genre_limit is None:
                continue
            added = add_candidates(fetch_search_tracks(client, genre, per_genre_target * 2, search_offset), genre, genre_limit)
            made_progress = made_progress or added > 0
        if not made_progress:
            break
        search_offset += per_genre_target * 2

    if duplicate_skip_count:
        print(f"Warning: skipped {duplicate_skip_count} duplicate Deezer candidate(s).")
        for example in duplicate_examples:
            print(f"  duplicate candidate: {example}")

    return collected[:target_count]


def write_manifest(output_root: Path, tracks: list[dict]) -> None:
    output_root.mkdir(parents=True, exist_ok=True)
    manifest = {
        "source": "Deezer public API previews",
        "sourceApi": DEEZER_API_BASE,
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "trackCount": len(tracks),
        "tracks": tracks,
    }
    (output_root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def download_catalog(client: httpx.Client, output_root: Path, tracks: list[dict]) -> None:
    for index, track in enumerate(tracks, start=1):
        download_file(client, track["previewUrl"], output_root / track["audioFile"])
        if track.get("coverUrl"):
            try:
                download_file(client, track["coverUrl"], output_root / track["coverFile"])
            except Exception as exc:
                print(f"Cover skipped for {track['artistName']} - {track['title']}: {exc}")
                track["coverFile"] = None
        print(f"Downloaded {index}/{len(tracks)}: {track['artistName']} - {track['title']}")


def admin_headers() -> dict[str, str]:
    return {"X-Admin-Token": ADMIN_TOKEN}


def fetch_existing_track_keys(client: httpx.Client) -> dict[tuple[str, str], int]:
    existing: dict[tuple[str, str], int] = {}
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
        for item in items:
            existing[(str(item.get("artist") or "").casefold(), str(item.get("title") or "").casefold())] = int(item["id"])
        offset += len(items)
        if offset >= payload.get("total", 0) or not items:
            return existing


def import_track(client: httpx.Client, output_root: Path, track: dict, track_number: int) -> bool:
    audio_path = output_root / track["audioFile"]
    cover_path = output_root / track["coverFile"] if track.get("coverFile") else None
    data = {
        "title": track["title"],
        "artist_name": track["artistName"],
        "album_title": track["albumTitle"],
        "genre_name": track["genreName"],
        "year": str(track["year"]),
        "gradient": str(track["gradient"]),
        "track_number": str(track_number),
    }
    files = {
        "audio_file": (audio_path.name, audio_path.read_bytes(), detect_mime_type(audio_path)),
    }
    if cover_path is not None and cover_path.exists():
        files["cover_file"] = (cover_path.name, cover_path.read_bytes(), detect_mime_type(cover_path))

    response = client.post(
        f"{API_BASE_URL.rstrip('/')}/music/admin/upload-track",
        headers=admin_headers(),
        data=data,
        files=files,
        timeout=90.0,
    )
    if response.status_code == 409:
        print(f"Skipped duplicate in API: {track['artistName']} - {track['title']}")
        return False
    if response.is_error:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        print(
            f"Warning: import failed for {track['artistName']} - {track['title']} "
            f"({response.status_code}): {detail}"
        )
        return False
    track["beatquestTrackId"] = response.json()["id"]
    return True


def import_catalog(output_root: Path, tracks: list[dict]) -> tuple[int, list[dict]]:
    imported_count = 0
    catalog_tracks: list[dict] = []
    with httpx.Client(timeout=120.0) as client:
        existing_keys = fetch_existing_track_keys(client)
        for index, track in enumerate(tracks, start=1):
            key = track_identity(track)
            if key in existing_keys:
                print(f"Already in catalog: {track['artistName']} - {track['title']}")
                track["beatquestTrackId"] = existing_keys[key]
                catalog_tracks.append(track)
                continue
            if import_track(client, output_root, track, index):
                imported_count += 1
                existing_keys[key] = int(track["beatquestTrackId"])
                catalog_tracks.append(track)
                print(f"Imported {imported_count}: {track['artistName']} - {track['title']}")
    skipped_count = len(tracks) - len(catalog_tracks)
    if skipped_count:
        print(f"Warning: {skipped_count} track(s) were not imported and will not be written to manifest.")
    return imported_count, catalog_tracks


def load_manifest(output_root: Path) -> list[dict] | None:
    manifest_path = output_root / "manifest.json"
    if not manifest_path.exists():
        return None
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    tracks = payload.get("tracks")
    return tracks if isinstance(tracks, list) else None


def manifest_exclusions(tracks: list[dict]) -> tuple[set[int], set[tuple[str, str]]]:
    deezer_ids: set[int] = set()
    artist_titles: set[tuple[str, str]] = set()
    for track in tracks:
        deezer_id = track.get("deezerTrackId")
        if deezer_id:
            deezer_ids.add(int(deezer_id))
        artist_titles.add(track_identity(track))
    return deezer_ids, artist_titles


def merge_manifest_tracks(existing_tracks: list[dict], new_tracks: list[dict]) -> list[dict]:
    merged: list[dict] = []
    seen_deezer_ids: set[int] = set()
    seen_artist_titles: set[tuple[str, str]] = set()
    duplicate_count = 0
    for track in [*existing_tracks, *new_tracks]:
        deezer_id = int(track["deezerTrackId"]) if track.get("deezerTrackId") else None
        key = track_identity(track)
        if (deezer_id is not None and deezer_id in seen_deezer_ids) or key in seen_artist_titles:
            duplicate_count += 1
            continue
        if deezer_id is not None:
            seen_deezer_ids.add(deezer_id)
        seen_artist_titles.add(key)
        merged.append(track)
    if duplicate_count:
        print(f"Warning: removed {duplicate_count} duplicate track(s) while writing manifest.")
    return merged


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch and optionally import 30-second Deezer preview tracks.")
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--output-root", default=str(DEFAULT_OUTPUT_ROOT))
    parser.add_argument("--import", dest="should_import", action="store_true", help="Import downloaded previews into BeatQuest.")
    parser.add_argument("--reuse-manifest", action="store_true", help="Reuse an existing manifest instead of querying Deezer again.")
    parser.add_argument(
        "--append-existing",
        action="store_true",
        help="Treat --limit as additional new tracks and append them to the current manifest without refetching existing tracks.",
    )
    args = parser.parse_args()

    output_root = Path(args.output_root)
    existing_tracks = load_manifest(output_root) or []
    tracks = existing_tracks if args.reuse_manifest else None
    with httpx.Client(timeout=120.0) as client:
        if tracks is None:
            excluded_deezer_ids: set[int] = set()
            excluded_artist_titles: set[tuple[str, str]] = set()
            if args.append_existing:
                excluded_deezer_ids, excluded_artist_titles = manifest_exclusions(existing_tracks)
                print(
                    f"Append mode: keeping {len(existing_tracks)} existing manifest track(s), "
                    f"collecting {args.limit} new track(s)."
                )
            tracks = collect_tracks(
                client,
                args.limit,
                excluded_deezer_ids=excluded_deezer_ids,
                excluded_artist_titles=excluded_artist_titles,
            )
        if len(tracks) < args.limit:
            print(f"Warning: collected {len(tracks)} track(s), requested {args.limit}.")
        download_catalog(client, output_root, tracks)

    if args.should_import:
        imported_count, catalog_tracks = import_catalog(output_root, tracks)
        final_tracks = merge_manifest_tracks(existing_tracks, catalog_tracks) if args.append_existing else catalog_tracks
        write_manifest(output_root, final_tracks)
        print(
            f"Import finished. Imported: {imported_count}. "
            f"Manifest tracks: {len(final_tracks)}. Manifest: {output_root / 'manifest.json'}"
        )
    else:
        final_tracks = merge_manifest_tracks(existing_tracks, tracks) if args.append_existing else tracks
        write_manifest(output_root, final_tracks)
        print(f"Fetch finished. Tracks: {len(tracks)}. Manifest: {output_root / 'manifest.json'}")
    return 0 if tracks else 1


if __name__ == "__main__":
    raise SystemExit(main())
