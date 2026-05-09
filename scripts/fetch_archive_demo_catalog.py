import argparse
import json
import re
from pathlib import Path
from urllib.parse import quote

import httpx


ARCHIVE_SEARCH_URL = "https://archive.org/advancedsearch.php"
ARCHIVE_METADATA_URL = "https://archive.org/metadata/{identifier}"
ARCHIVE_DOWNLOAD_URL = "https://archive.org/download/{identifier}/{file_name}"
DEFAULT_OUTPUT_ROOT = Path("test_data/import/archive_demo")
DEFAULT_MAX_AUDIO_SIZE_BYTES = 5 * 1024 * 1024
MIXED_PRESET_GENRES = [
    ("Ambient", "ambient"),
    ("Electronic", "electronica OR techno OR idm"),
    ("Jazz", "jazz"),
    ("Rock", "rock"),
    ("Hip-Hop", "\"hip hop\" OR beats"),
    ("Instrumental", "instrumental"),
    ("Pop", "pop"),
]


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "archive-item"


def clean_title(value: str | None, fallback: str) -> str:
    title = (value or fallback).strip()
    return re.sub(r"\s+", " ", title)


def guess_genre(subject: object) -> str:
    text = " ".join(subject if isinstance(subject, list) else [str(subject or "")]).lower()
    mapping = [
        ("ambient", "Ambient"),
        ("electronic", "Electronic"),
        ("electronica", "Electronic"),
        ("idm", "Electronic"),
        ("techno", "Electronic"),
        ("house", "Electronic"),
        ("rock", "Rock"),
        ("pop", "Pop"),
        ("jazz", "Jazz"),
        ("hip hop", "Hip-Hop"),
        ("instrumental", "Instrumental"),
    ]
    for marker, genre in mapping:
        if marker in text:
            return genre
    return "Electronic"


def gradient_for_index(index: int) -> int:
    return index % 12


def archive_file_url(identifier: str, file_name: str) -> str:
    return ARCHIVE_DOWNLOAD_URL.format(identifier=quote(identifier), file_name=quote(file_name))


def search_items(client: httpx.Client, rows: int, page: int, subject_query: str | None = None) -> list[dict]:
    query = "collection:netlabels AND mediatype:audio AND licenseurl:*creativecommons.org*"
    if subject_query:
        query = f"{query} AND subject:({subject_query})"
    params = {
        "q": query,
        "fl[]": ["identifier", "title", "creator", "licenseurl"],
        "rows": rows,
        "page": page,
        "output": "json",
        "sort[]": "downloads desc",
    }
    response = client.get(ARCHIVE_SEARCH_URL, params=params)
    response.raise_for_status()
    return response.json()["response"]["docs"]


def choose_audio_files(files: list[dict], max_tracks: int, max_audio_size_bytes: int) -> list[dict]:
    candidates = []
    for file_info in files:
        name = file_info.get("name", "")
        size = int(file_info.get("size") or 0)
        if not name.casefold().endswith(".mp3"):
            continue
        if size <= 0 or size > max_audio_size_bytes:
            continue
        candidates.append(file_info)
    return candidates[:max_tracks]


def choose_cover_file(files: list[dict]) -> dict | None:
    image_files = [
        file_info for file_info in files
        if file_info.get("name", "").casefold().endswith((".jpg", ".jpeg", ".png"))
    ]
    non_thumb = [file_info for file_info in image_files if "thumb" not in file_info.get("name", "").casefold()]
    return (non_thumb or image_files or [None])[0]


def download_file(client: httpx.Client, url: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with client.stream("GET", url, follow_redirects=True) as response:
        response.raise_for_status()
        with target.open("wb") as handle:
            for chunk in response.iter_bytes():
                handle.write(chunk)


def prepare_album(
    client: httpx.Client,
    item: dict,
    output_root: Path,
    album_index: int,
    max_tracks: int,
    max_audio_size_bytes: int,
    genre_name: str | None = None,
) -> dict | None:
    identifier = item["identifier"]
    metadata_response = client.get(ARCHIVE_METADATA_URL.format(identifier=quote(identifier)))
    metadata_response.raise_for_status()
    metadata = metadata_response.json()
    files = metadata.get("files", [])
    audio_files = choose_audio_files(files, max_tracks, max_audio_size_bytes)
    if not audio_files:
        return None

    meta = metadata.get("metadata", {})
    artist_name = clean_title(meta.get("creator") or item.get("creator"), "Internet Archive Artist")
    album_title = clean_title(meta.get("title") or item.get("title"), identifier)
    album_dir = output_root / f"{slugify(artist_name)}-{slugify(album_title)}"
    album_dir.mkdir(parents=True, exist_ok=True)

    cover_file = choose_cover_file(files)
    cover_target = album_dir / "album-cover.jpg"
    if cover_file is not None:
        download_file(client, archive_file_url(identifier, cover_file["name"]), cover_target)
    else:
        cover_target.write_bytes(
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
            b"\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        cover_target = album_dir / "album-cover.png"

    tracks = []
    for track_index, file_info in enumerate(audio_files, start=1):
        source_name = file_info["name"]
        extension = Path(source_name).suffix or ".mp3"
        safe_name = f"{track_index:02d} - {slugify(clean_title(file_info.get('title'), Path(source_name).stem))}{extension}"
        download_file(client, archive_file_url(identifier, source_name), album_dir / safe_name)
        tracks.append(
            {
                "fileName": safe_name,
                "title": clean_title(file_info.get("title"), Path(source_name).stem),
                "trackNumber": track_index,
            }
        )

    album_json = {
        "artistName": artist_name,
        "albumTitle": album_title,
        "genreName": genre_name or guess_genre(meta.get("subject")),
        "year": int(str(meta.get("publicdate") or "2026")[:4]) if str(meta.get("publicdate") or "")[:4].isdigit() else 2026,
        "gradient": gradient_for_index(album_index),
        "tracks": tracks,
    }
    (album_dir / "album.json").write_text(json.dumps(album_json, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "identifier": identifier,
        "title": album_title,
        "artist": artist_name,
        "licenseUrl": meta.get("licenseurl") or item.get("licenseurl"),
        "sourceUrl": f"https://archive.org/details/{identifier}",
        "trackCount": len(tracks),
        "genreName": album_json["genreName"],
    }


def fetch_items_for_genre(
    client: httpx.Client,
    output_root: Path,
    *,
    genre_name: str,
    subject_query: str,
    album_target: int,
    tracks_per_album: int,
    max_audio_size_bytes: int,
    page: int,
    used_identifiers: set[str],
    start_index: int,
) -> list[dict]:
    prepared = []
    for item in search_items(client, rows=max(16, album_target * 8), page=page, subject_query=subject_query):
        identifier = item.get("identifier")
        if not identifier or identifier in used_identifiers:
            continue
        if len(prepared) >= album_target:
            break
        try:
            album_license = prepare_album(
                client,
                item,
                output_root,
                start_index + len(prepared),
                tracks_per_album,
                max_audio_size_bytes,
                genre_name=genre_name,
            )
        except Exception as exc:
            print(f"Skipped {identifier}: {exc}")
            continue
        if album_license is not None:
            used_identifiers.add(identifier)
            prepared.append(album_license)
            print(
                f"Prepared [{genre_name}] {album_license['artist']} - "
                f"{album_license['title']} ({album_license['trackCount']} tracks)"
            )
    return prepared


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch a small legal demo music catalog from Internet Archive Netlabels.")
    parser.add_argument("--output-root", default=str(DEFAULT_OUTPUT_ROOT))
    parser.add_argument("--albums", type=int, default=3)
    parser.add_argument("--tracks-per-album", type=int, default=4)
    parser.add_argument("--max-audio-mb", type=int, default=5)
    parser.add_argument("--page", type=int, default=1)
    parser.add_argument("--preset", choices=["mixed"], default=None)
    parser.add_argument("--albums-per-genre", type=int, default=1)
    args = parser.parse_args()

    output_root = Path(args.output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    licenses = []
    used_identifiers = set()

    with httpx.Client(timeout=120.0) as client:
        if args.preset == "mixed":
            for genre_name, subject_query in MIXED_PRESET_GENRES:
                licenses.extend(
                    fetch_items_for_genre(
                        client,
                        output_root,
                        genre_name=genre_name,
                        subject_query=subject_query,
                        album_target=args.albums_per_genre,
                        tracks_per_album=args.tracks_per_album,
                        max_audio_size_bytes=args.max_audio_mb * 1024 * 1024,
                        page=args.page,
                        used_identifiers=used_identifiers,
                        start_index=len(licenses),
                    )
                )
        else:
            for item in search_items(client, rows=max(20, args.albums * 8), page=args.page):
                if len(licenses) >= args.albums:
                    break
                try:
                    album_license = prepare_album(
                        client,
                        item,
                        output_root,
                        len(licenses),
                        args.tracks_per_album,
                        args.max_audio_mb * 1024 * 1024,
                    )
                except Exception as exc:
                    print(f"Skipped {item.get('identifier')}: {exc}")
                    continue
                if album_license is not None:
                    licenses.append(album_license)
                    print(
                        f"Prepared {album_license['artist']} - "
                        f"{album_license['title']} ({album_license['trackCount']} tracks)"
                    )

    (output_root / "licenses.json").write_text(json.dumps(licenses, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Done. Albums: {len(licenses)}. Output: {output_root}")
    return 0 if licenses else 1


if __name__ == "__main__":
    raise SystemExit(main())
