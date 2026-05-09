import json
import mimetypes
import os
from contextlib import ExitStack
from pathlib import Path

import httpx


API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost/api")
ADMIN_TOKEN = os.getenv("MUSIC_ADMIN_TOKEN", os.getenv("ADMIN_TOKEN", "beatquest-admin"))
IMPORT_ROOT = Path(os.getenv("IMPORT_ROOT", "test_data/import"))


def strip_file_extension(file_name: str) -> str:
    return Path(file_name).stem


def normalize_stem(file_name: str) -> str:
    return strip_file_extension(file_name).strip().lower()


def detect_mime_type(path: Path) -> str:
    mime_type, _ = mimetypes.guess_type(path.name)
    return mime_type or "application/octet-stream"


def is_audio_file(path: Path) -> bool:
    mime_type = detect_mime_type(path)
    return mime_type.startswith("audio/") or mime_type == "application/ogg"


def is_image_file(path: Path) -> bool:
    return detect_mime_type(path).startswith("image/")


def find_configured_track(config: dict, path: Path) -> dict | None:
    for item in config.get("tracks", []):
        configured_name = str(item.get("fileName") or item.get("clientFileName") or "").strip()
        if configured_name and configured_name.casefold() == path.name.casefold():
            return item
    return None


def parse_track_metadata(path: Path, index: int, config: dict | None = None) -> dict:
    configured_track = find_configured_track(config or {}, path)
    if configured_track is not None:
        return {
            "clientFileName": path.name,
            "title": str(configured_track.get("title") or strip_file_extension(path.name)).strip(),
            "trackNumber": int(configured_track.get("trackNumber") or index + 1),
        }

    base_name = strip_file_extension(path.name).strip()
    title = base_name
    track_number = index + 1

    if " - " in base_name:
        prefix, remainder = base_name.split(" - ", 1)
        if prefix.isdigit():
            track_number = int(prefix)
            title = remainder.strip() or title

    return {
        "clientFileName": path.name,
        "title": title,
        "trackNumber": track_number,
    }


def load_album_config(album_dir: Path) -> dict:
    config_path = album_dir / "album.json"
    if not config_path.exists():
        raise FileNotFoundError("album.json not found")

    config = json.loads(config_path.read_text(encoding="utf-8"))
    required_fields = ("artistName", "albumTitle", "genreName", "year", "gradient")
    missing = [field for field in required_fields if field not in config]
    if missing:
        raise ValueError(f"album.json is missing fields: {', '.join(missing)}")
    return config


def find_album_cover(album_dir: Path) -> Path:
    candidates = [
        path for path in sorted(album_dir.iterdir())
        if path.is_file() and path.stem.lower() == "album-cover" and is_image_file(path)
    ]
    if not candidates:
        raise FileNotFoundError("album-cover.* image not found")
    return candidates[0]


def collect_audio_files(album_dir: Path) -> list[Path]:
    audio_files = [
        path for path in sorted(album_dir.iterdir())
        if path.is_file() and is_audio_file(path)
    ]
    if not audio_files:
        raise FileNotFoundError("no audio files found")
    return audio_files


def collect_track_cover_map(album_dir: Path, album_cover_path: Path) -> dict[str, Path]:
    track_cover_map = {}
    for path in sorted(album_dir.iterdir()):
        if not path.is_file() or path == album_cover_path or not is_image_file(path):
            continue
        stem = normalize_stem(path.name)
        if stem in track_cover_map:
            raise ValueError(f"duplicate track cover stem: {stem}")
        track_cover_map[stem] = path
    return track_cover_map


def build_request_payload(album_dir: Path) -> tuple[dict, list[tuple[str, tuple]]]:
    config = load_album_config(album_dir)
    album_cover_path = find_album_cover(album_dir)
    audio_files = collect_audio_files(album_dir)
    track_cover_map = collect_track_cover_map(album_dir, album_cover_path)
    manifest_tracks = [parse_track_metadata(path, index, config) for index, path in enumerate(audio_files)]

    data = {
        "artist_name": str(config["artistName"]).strip(),
        "album_title": str(config["albumTitle"]).strip(),
        "genre_name": str(config["genreName"]).strip(),
        "year": str(config["year"]),
        "gradient": str(config["gradient"]),
        "manifest": json.dumps({"tracks": manifest_tracks}, ensure_ascii=False),
    }

    files = []
    with ExitStack() as stack:
        album_cover_handle = stack.enter_context(album_cover_path.open("rb"))
        files.append(("album_cover_file", (album_cover_path.name, album_cover_handle.read(), detect_mime_type(album_cover_path))))

        for audio_path in audio_files:
            audio_handle = stack.enter_context(audio_path.open("rb"))
            files.append(("audio_files", (audio_path.name, audio_handle.read(), detect_mime_type(audio_path))))

            track_cover_path = track_cover_map.get(normalize_stem(audio_path.name))
            if track_cover_path is not None:
                track_cover_handle = stack.enter_context(track_cover_path.open("rb"))
                files.append(("track_cover_files", (track_cover_path.name, track_cover_handle.read(), detect_mime_type(track_cover_path))))

    return data, files


def import_album(client: httpx.Client, album_dir: Path) -> tuple[bool, str]:
    try:
        data, files = build_request_payload(album_dir)
    except Exception as exc:
        return False, f"{album_dir.name}: {exc}"

    response = client.post(
        f"{API_BASE_URL.rstrip('/')}/music/admin/upload-album",
        headers={"X-Admin-Token": ADMIN_TOKEN},
        data=data,
        files=files,
    )
    if response.is_success:
        track_count = len(response.json())
        return True, f"{album_dir.name}: imported {track_count} track(s)"

    try:
        error_detail = response.json().get("detail", response.text)
    except ValueError:
        error_detail = response.text
    return False, f"{album_dir.name}: {response.status_code} {error_detail}"


def main() -> int:
    if not IMPORT_ROOT.exists():
        print(f"Import root not found: {IMPORT_ROOT}")
        return 1

    album_dirs = sorted(path for path in IMPORT_ROOT.iterdir() if path.is_dir() and not path.name.startswith("_"))
    if not album_dirs:
        print(f"No album directories found in {IMPORT_ROOT}")
        return 1

    print(f"Importing albums from {IMPORT_ROOT} via {API_BASE_URL.rstrip('/')}/music/admin/upload-album")
    success_count = 0
    failure_count = 0

    with httpx.Client(timeout=120.0) as client:
        for album_dir in album_dirs:
            ok, message = import_album(client, album_dir)
            print(message)
            if ok:
                success_count += 1
            else:
                failure_count += 1

    print(f"Done. Successful albums: {success_count}. Failed albums: {failure_count}.")
    return 0 if failure_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
