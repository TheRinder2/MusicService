import json
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import httpx
import jwt
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError
from sqlalchemy import Select, delete, func, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from config import settings
from database import Base, SessionLocal, engine, get_db
from media import detect_audio_duration, sanitize_slug, upload_binary
from models import Album, Artist, ArtistApplication, ArtistMembership, Genre, Track, TrackAudioFeatures
from schemas import (
    AdminAlbumOption,
    AdminAlbumUploadManifest,
    AdminAlbumUpdateRequest,
    AdminArtistApplicationReviewRequest,
    AdminArtistOption,
    AdminArtistUpdateRequest,
    AdminCatalogOptionsResponse,
    AdminGenreOption,
    AdminGenreUpdateRequest,
    AdminOverviewResponse,
    AdminTrackListResponse,
    AdminTrackResponse,
    AdminTrackUpdateRequest,
    AudioAnalysisOverviewResponse,
    AlbumResponse,
    ArtistApplicationCreateRequest,
    ArtistApplicationResponse,
    ArtistProfileResponse,
    ArtistResponse,
    GenreResponse,
    HomeResponse,
    SearchResponse,
    TrackAudioFeaturesResponse,
    TrackResponse,
)
from seed import ensure_seed_data

bearer_scheme = HTTPBearer(auto_error=False)
ARTIST_APPLICATION_STATUSES = {"pending", "approved", "rejected"}
MAX_UPLOAD_FILE_SIZE_BYTES = 20 * 1024 * 1024
MAX_ALBUM_AUDIO_FILES = 30
MAX_ALBUM_TRACK_COVER_FILES = 30
ALLOWED_AUDIO_EXTENSIONS = {".aac", ".flac", ".m4a", ".mp3", ".oga", ".ogg", ".opus", ".wav"}
ALLOWED_AUDIO_MIME_TYPES = {
    "audio/aac",
    "audio/flac",
    "audio/m4a",
    "audio/mp4",
    "audio/mpeg",
    "audio/ogg",
    "audio/opus",
    "audio/wav",
    "audio/wave",
    "audio/x-flac",
    "audio/x-m4a",
    "audio/x-wav",
}
ALLOWED_IMAGE_EXTENSIONS = {".jpeg", ".jpg", ".png", ".webp"}
ALLOWED_IMAGE_MIME_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}


def format_duration(duration_sec: int) -> str:
    return f"{duration_sec // 60}:{duration_sec % 60:02d}"


def format_compact(number: int) -> str:
    if number >= 1_000_000:
        value = number / 1_000_000
        return f"{value:.1f}M".replace(".0", "")
    if number >= 1_000:
        value = number / 1_000
        return f"{value:.1f}K".replace(".0", "")
    return str(number)


def media_url(path: str | None) -> str | None:
    if not path:
        return None
    return f"{settings.public_media_base_url.rstrip('/')}/{path}?v={settings.media_version}"


def require_admin_token(x_admin_token: str | None = Header(default=None)) -> None:
    if x_admin_token != settings.admin_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid admin token")


def verify_access_token_with_user_service(access_token: str) -> int:
    try:
        response = httpx.post(
            f"{settings.user_service_url.rstrip('/')}/internal/auth/verify-access-token",
            json={"accessToken": access_token},
            headers={"X-Internal-Service-Token": settings.internal_service_token},
            timeout=5.0,
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="User service is unavailable") from exc

    if response.status_code == status.HTTP_401_UNAUTHORIZED:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    if response.status_code >= 400:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="User service token verification failed")

    try:
        return int(response.json()["userId"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Invalid user service response") from exc


def get_current_user_id(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> int:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token is required")
    access_token = credentials.credentials
    try:
        payload = jwt.decode(access_token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc
    if payload.get("type") != "access" or not payload.get("sub"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    try:
        token_user_id = int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc
    if not payload.get("sid"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    verified_user_id = verify_access_token_with_user_service(access_token)
    if verified_user_id != token_user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    return verified_user_id


def to_track_response(track: Track) -> TrackResponse:
    return TrackResponse(
        id=track.id,
        title=track.title,
        artist=track.artist.name,
        artistId=track.artist_id,
        album=track.album.title,
        albumId=track.album_id,
        duration=format_duration(track.duration_sec),
        durationSec=track.duration_sec,
        gradient=track.gradient,
        genre=track.genre.name,
        plays=format_compact(track.plays_count),
        playsCount=track.plays_count,
        audioUrl=media_url(track.audio_path) or "",
        coverUrl=media_url(track.cover_path or track.album.cover_path),
        trackNumber=track.track_number,
        audioFeatures=to_audio_features_response(track.audio_features) if track.audio_features else None,
    )


def to_audio_features_response(features: TrackAudioFeatures) -> TrackAudioFeaturesResponse:
    return TrackAudioFeaturesResponse(
        tempoBpm=features.tempo_bpm,
        rmsEnergy=features.rms_energy,
        loudnessProxy=features.loudness_proxy,
        spectralCentroid=features.spectral_centroid,
        spectralBandwidth=features.spectral_bandwidth,
        zeroCrossingRate=features.zero_crossing_rate,
        onsetStrength=features.onset_strength,
        rhythmDensity=features.rhythm_density,
        dynamicRange=features.dynamic_range,
        calmScore=features.calm_score,
        energeticScore=features.energetic_score,
        focusScore=features.focus_score,
        analyzerVersion=features.analyzer_version,
        analyzedAt=features.analyzed_at,
        error=features.error,
    )


def to_admin_track_response(track: Track) -> AdminTrackResponse:
    base = to_track_response(track)
    return AdminTrackResponse(**base.model_dump(), year=track.album.year)


def to_admin_genre_option(genre: Genre, track_count: int) -> AdminGenreOption:
    return AdminGenreOption(
        id=genre.id,
        name=genre.name,
        gradient=genre.gradient,
        trackCount=track_count,
    )


def to_admin_artist_option(artist: Artist, album_count: int, track_count: int) -> AdminArtistOption:
    return AdminArtistOption(
        id=artist.id,
        name=artist.name,
        gradient=artist.gradient,
        followersCount=artist.followers,
        albumCount=album_count,
        trackCount=track_count,
        bio=artist.bio,
        coverUrl=media_url(artist.cover_path),
    )


def to_admin_album_option(album: Album, track_count: int) -> AdminAlbumOption:
    return AdminAlbumOption(
        id=album.id,
        title=album.title,
        artistId=album.artist_id,
        artistName=album.artist.name,
        year=album.year,
        gradient=album.gradient,
        trackCount=track_count,
        coverUrl=media_url(album.cover_path),
    )


def to_album_response(album: Album) -> AlbumResponse:
    return AlbumResponse(
        id=album.id,
        title=album.title,
        artist=album.artist.name,
        artistId=album.artist_id,
        year=album.year,
        gradient=album.gradient,
        coverUrl=media_url(album.cover_path),
    )


def to_artist_response(artist: Artist) -> ArtistResponse:
    return ArtistResponse(
        id=artist.id,
        name=artist.name,
        followers=format_compact(artist.followers),
        followersCount=artist.followers,
        gradient=artist.gradient,
        bio=artist.bio,
        coverUrl=media_url(artist.cover_path),
    )


def to_artist_application_response(application: ArtistApplication) -> ArtistApplicationResponse:
    return ArtistApplicationResponse(
        id=application.id,
        userId=application.user_id,
        artistName=application.artist_name,
        status=application.status,
        artistId=application.artist_id,
        artist=to_artist_response(application.artist) if application.artist else None,
        adminNote=application.admin_note,
        createdAt=application.created_at,
        reviewedAt=application.reviewed_at,
    )


def to_artist_profile_response(membership: ArtistMembership) -> ArtistProfileResponse:
    return ArtistProfileResponse(artist=to_artist_response(membership.artist), role=membership.role)


def track_load_options():
    return (joinedload(Track.artist), joinedload(Track.album), joinedload(Track.genre), joinedload(Track.audio_features))


def normalize_required_text(value: str, field_name: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise HTTPException(status_code=400, detail=f"{field_name} cannot be empty")
    return normalized


def validate_admin_numeric_inputs(year: int, gradient: int, track_number: int | None = None) -> None:
    if not 1900 <= year <= 2100:
        raise HTTPException(status_code=400, detail="Year must be between 1900 and 2100")
    if not 0 <= gradient <= 11:
        raise HTTPException(status_code=400, detail="Gradient must be between 0 and 11")
    if track_number is not None and not 1 <= track_number <= 999:
        raise HTTPException(status_code=400, detail="Track number must be between 1 and 999")


def normalize_admin_release_inputs(
    artist_name: str,
    album_title: str,
    genre_name: str,
    year: int,
    gradient: int,
) -> tuple[str, str, str]:
    normalized_artist_name = normalize_required_text(artist_name, "Artist name")
    normalized_album_title = normalize_required_text(album_title, "Album title")
    normalized_genre_name = normalize_required_text(genre_name, "Genre name")
    validate_admin_numeric_inputs(year, gradient)
    return normalized_artist_name, normalized_album_title, normalized_genre_name


def is_sqlite_database() -> bool:
    return settings.database_url.startswith("sqlite")


def apply_track_filters(
    stmt: Select,
    genre: str | None,
    artist_id: int | None,
    album_id: int | None,
    year: int | None,
    ids: list[int] | None,
    q: str | None,
):
    if genre:
        stmt = stmt.where(Genre.name == genre)
    if artist_id:
        stmt = stmt.where(Track.artist_id == artist_id)
    if album_id:
        stmt = stmt.where(Track.album_id == album_id)
    if year:
        stmt = stmt.where(Album.year == year)
    if ids:
        stmt = stmt.where(Track.id.in_(ids))
    if q:
        pattern = f"%{q.lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Track.title).like(pattern),
                func.lower(Artist.name).like(pattern),
                func.lower(Album.title).like(pattern),
                func.lower(Genre.name).like(pattern),
            )
        )
    return stmt


def sync_track_sequence(db: Session) -> None:
    if is_sqlite_database():
        return
    db.execute(text("SELECT setval('tracks_id_seq', COALESCE((SELECT MAX(id) FROM tracks), 1))"))


def upsert_audio_features(db: Session, track: Track, payload: dict, error: str | None = None) -> TrackAudioFeatures:
    features = track.audio_features
    if features is None:
        features = TrackAudioFeatures(track_id=track.id)
        db.add(features)

    field_map = {
        "tempoBpm": "tempo_bpm",
        "rmsEnergy": "rms_energy",
        "loudnessProxy": "loudness_proxy",
        "spectralCentroid": "spectral_centroid",
        "spectralBandwidth": "spectral_bandwidth",
        "zeroCrossingRate": "zero_crossing_rate",
        "onsetStrength": "onset_strength",
        "rhythmDensity": "rhythm_density",
        "dynamicRange": "dynamic_range",
        "calmScore": "calm_score",
        "energeticScore": "energetic_score",
        "focusScore": "focus_score",
    }
    for source_field, model_field in field_map.items():
        setattr(features, model_field, float(payload.get(source_field, 0.0)))
    features.analyzer_version = str(payload.get("analyzerVersion") or "audio-wave-v2")
    features.analyzed_at = datetime.utcnow()
    features.error = error
    return features


def request_audio_analysis(track: Track) -> dict:
    try:
        response = httpx.post(
            f"{settings.audio_analysis_service_url.rstrip('/')}/analyze",
            json={
                "trackId": track.id,
                "title": track.title,
                "artist": track.artist.name,
                "genre": track.genre.name,
                "audioUrl": media_url(track.audio_path) or "",
            },
            timeout=90.0,
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Audio analysis service is unavailable") from exc

    if response.status_code >= 400:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Audio analysis failed: {detail}")
    return response.json()


def get_or_create_genre(db: Session, genre_name: str, gradient: int, update_existing: bool = False) -> Genre:
    genre = db.execute(select(Genre).where(func.lower(Genre.name) == genre_name.lower())).scalar_one_or_none()
    if genre is None:
        genre = Genre(name=genre_name, gradient=gradient)
        db.add(genre)
        db.flush()
    elif update_existing:
        genre.gradient = gradient
    return genre


def get_or_create_artist(
    db: Session,
    artist_name: str,
    gradient: int,
    followers_count: int | None = None,
    artist_bio: str | None = None,
    update_existing: bool = False,
) -> Artist:
    artist = db.execute(select(Artist).where(func.lower(Artist.name) == artist_name.lower())).scalar_one_or_none()
    if artist is None:
        artist = Artist(
            name=artist_name,
            followers=followers_count or 0,
            gradient=gradient,
            bio=artist_bio,
            cover_path=None,
        )
        db.add(artist)
        db.flush()
    elif update_existing:
        artist.gradient = gradient
        if followers_count is not None:
            artist.followers = followers_count
        if artist_bio:
            artist.bio = artist_bio
    return artist


def get_or_create_album(db: Session, album_title: str, artist_id: int, year: int, gradient: int, update_existing: bool = False) -> Album:
    album = db.execute(
        select(Album)
        .where(func.lower(Album.title) == album_title.lower(), Album.artist_id == artist_id)
        .options(joinedload(Album.artist))
    ).scalar_one_or_none()
    if album is None:
        album = Album(
            title=album_title,
            year=year,
            gradient=gradient,
            cover_path=None,
            artist_id=artist_id,
        )
        db.add(album)
        db.flush()
    elif update_existing:
        album.year = year
        album.gradient = gradient
    return album


def ensure_track_not_duplicate(db: Session, title: str, artist_id: int, exclude_track_id: int | None = None) -> None:
    stmt = select(Track).where(func.lower(Track.title) == title.strip().lower(), Track.artist_id == artist_id)
    if exclude_track_id is not None:
        stmt = stmt.where(Track.id != exclude_track_id)
    duplicate = db.execute(stmt).scalar_one_or_none()
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="Track with this title already exists for the artist")


def ensure_unique_artist_name(db: Session, name: str, exclude_artist_id: int | None = None) -> None:
    stmt = select(Artist).where(func.lower(Artist.name) == name.lower())
    if exclude_artist_id is not None:
        stmt = stmt.where(Artist.id != exclude_artist_id)
    existing = db.execute(stmt).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail="Artist with this name already exists")


def ensure_unique_genre_name(db: Session, name: str, exclude_genre_id: int | None = None) -> None:
    stmt = select(Genre).where(func.lower(Genre.name) == name.lower())
    if exclude_genre_id is not None:
        stmt = stmt.where(Genre.id != exclude_genre_id)
    existing = db.execute(stmt).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail="Genre with this name already exists")


def ensure_unique_album_title_for_artist(
    db: Session,
    title: str,
    artist_id: int,
    exclude_album_id: int | None = None,
) -> None:
    stmt = select(Album).where(func.lower(Album.title) == title.lower(), Album.artist_id == artist_id)
    if exclude_album_id is not None:
        stmt = stmt.where(Album.id != exclude_album_id)
    existing = db.execute(stmt).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail="Album with this title already exists for the artist")


def cleanup_orphan_catalog_entities(
    db: Session,
    album_ids: set[int] | None = None,
    artist_ids: set[int] | None = None,
    genre_ids: set[int] | None = None,
) -> None:
    tracked_artist_ids = set(artist_ids or set())

    for album_id in album_ids or set():
        album = db.get(Album, album_id)
        if album is None:
            continue
        tracked_artist_ids.add(album.artist_id)
        album_track_count = db.scalar(select(func.count(Track.id)).where(Track.album_id == album_id)) or 0
        if album_track_count == 0:
            db.delete(album)

    db.flush()


def parse_album_upload_manifest(manifest: str) -> AdminAlbumUploadManifest:
    # The manifest is the only reliable way to preserve edited titles and track numbers from the admin UI.
    try:
        raw_manifest = json.loads(manifest)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid manifest JSON: {exc.msg}") from exc

    try:
        return AdminAlbumUploadManifest.model_validate(raw_manifest)
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=exc.errors()) from exc


def normalize_filename(name: str, field_name: str) -> str:
    normalized = (name or "").strip()
    if not normalized:
        raise HTTPException(status_code=400, detail=f"{field_name} must have a filename")
    return normalized


def normalize_file_stem(name: str, field_name: str) -> str:
    filename = normalize_filename(name, field_name)
    stem = Path(filename).stem.strip().casefold()
    if not stem:
        raise HTTPException(status_code=400, detail=f"{field_name} must have a valid filename")
    return stem


def validate_upload_type(
    upload_file: UploadFile,
    field_name: str,
    *,
    allowed_extensions: set[str],
    allowed_mime_types: set[str],
    media_kind: str,
) -> None:
    filename = normalize_filename(upload_file.filename or "", field_name)
    extension = Path(filename).suffix.casefold()
    if extension not in allowed_extensions:
        raise HTTPException(status_code=400, detail=f"Unsupported {media_kind} file type")
    content_type = (upload_file.content_type or "").split(";", 1)[0].strip().casefold()
    if content_type and content_type not in allowed_mime_types:
        raise HTTPException(status_code=400, detail=f"Unsupported {media_kind} file type")


def validate_audio_upload(upload_file: UploadFile, field_name: str = "Audio file") -> None:
    validate_upload_type(
        upload_file,
        field_name,
        allowed_extensions=ALLOWED_AUDIO_EXTENSIONS,
        allowed_mime_types=ALLOWED_AUDIO_MIME_TYPES,
        media_kind="audio",
    )


def validate_image_upload(upload_file: UploadFile, field_name: str = "Image file") -> None:
    validate_upload_type(
        upload_file,
        field_name,
        allowed_extensions=ALLOWED_IMAGE_EXTENSIONS,
        allowed_mime_types=ALLOWED_IMAGE_MIME_TYPES,
        media_kind="image",
    )


def map_upload_files_by_filename(upload_files: list[UploadFile], field_name: str) -> dict[str, UploadFile]:
    mapped_files: dict[str, UploadFile] = {}
    for upload_file in upload_files:
        filename = normalize_filename(upload_file.filename or "", field_name)
        key = filename.casefold()
        if key in mapped_files:
            raise HTTPException(status_code=400, detail=f"Duplicate {field_name.lower()} filename: {filename}")
        mapped_files[key] = upload_file
    return mapped_files


def map_upload_files_by_stem(upload_files: list[UploadFile], field_name: str) -> dict[str, UploadFile]:
    # Track covers intentionally match audio by stem so .flac + .jpg and .mp3 + .webp both work.
    mapped_files: dict[str, UploadFile] = {}
    for upload_file in upload_files:
        filename = normalize_filename(upload_file.filename or "", field_name)
        key = normalize_file_stem(filename, field_name)
        if key in mapped_files:
            raise HTTPException(status_code=400, detail=f"Duplicate {field_name.lower()} stem: {filename}")
        mapped_files[key] = upload_file
    return mapped_files


async def read_upload_bytes(upload_file: UploadFile, field_name: str) -> bytes:
    content = await upload_file.read()
    if not content:
        raise HTTPException(status_code=400, detail=f"{field_name} is empty")
    if len(content) > MAX_UPLOAD_FILE_SIZE_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=f"{field_name} is too large")
    return content


def detect_upload_duration(upload_file: UploadFile, audio_bytes: bytes) -> int:
    try:
        return detect_audio_duration(upload_file.filename or "track.bin", audio_bytes)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to read audio metadata: {exc}") from exc


def prepare_catalog_entities(
    db: Session,
    artist_name: str,
    album_title: str,
    genre_name: str,
    year: int,
    gradient: int,
) -> tuple[Artist, Genre, Album]:
    artist = get_or_create_artist(db, artist_name, gradient)
    genre = get_or_create_genre(db, genre_name, gradient)
    album = get_or_create_album(db, album_title, artist.id, year, gradient)
    return artist, genre, album


def build_upload_key(base_path: str, slug: str, filename: str | None, fallback_extension: str) -> str:
    extension = Path(filename or "").suffix or fallback_extension
    return f"{base_path}/{slug}{extension}"


def unique_upload_slug(slug: str) -> str:
    return f"{slug}-{uuid4().hex[:12]}"


def upload_media_asset(
    base_path: str,
    slug: str,
    filename: str | None,
    content: bytes,
    content_type: str | None,
    fallback_extension: str,
) -> str:
    return upload_binary(
        build_upload_key(base_path, slug, filename, fallback_extension),
        content,
        content_type,
    )


def apply_album_artwork(album: Album, artist: Artist, album_cover_key: str | None) -> None:
    if not album_cover_key:
        return
    album.cover_path = album_cover_key
    if artist.cover_path is None:
        artist.cover_path = album_cover_key


def create_track_record(
    db: Session,
    *,
    title: str,
    duration_sec: int,
    gradient: int,
    audio_path: str,
    cover_path: str | None,
    track_number: int,
    artist_id: int,
    album_id: int,
    genre_id: int,
) -> Track:
    track = Track(
        title=title,
        duration_sec=duration_sec,
        plays_count=0,
        gradient=gradient,
        audio_path=audio_path,
        cover_path=cover_path,
        track_number=track_number,
        artist_id=artist_id,
        album_id=album_id,
        genre_id=genre_id,
    )
    db.add(track)
    db.flush()
    return track

    for artist_id in tracked_artist_ids:
        artist = db.get(Artist, artist_id)
        if artist is None:
            continue
        artist_track_count = db.scalar(select(func.count(Track.id)).where(Track.artist_id == artist_id)) or 0
        artist_album_count = db.scalar(select(func.count(Album.id)).where(Album.artist_id == artist_id)) or 0
        if artist_track_count == 0 and artist_album_count == 0:
            db.delete(artist)

    for genre_id in genre_ids or set():
        genre = db.get(Genre, genre_id)
        if genre is None:
            continue
        genre_track_count = db.scalar(select(func.count(Track.id)).where(Track.genre_id == genre_id)) or 0
        if genre_track_count == 0:
            db.delete(genre)

    db.flush()


def get_latest_artist_application(db: Session, user_id: int) -> ArtistApplication | None:
    return db.execute(
        select(ArtistApplication)
        .options(joinedload(ArtistApplication.artist))
        .where(ArtistApplication.user_id == user_id)
        .order_by(ArtistApplication.created_at.desc(), ArtistApplication.id.desc())
    ).scalars().first()


def get_artist_membership(db: Session, user_id: int) -> ArtistMembership | None:
    return db.execute(
        select(ArtistMembership)
        .options(joinedload(ArtistMembership.artist))
        .where(ArtistMembership.user_id == user_id)
        .order_by(ArtistMembership.id.asc())
    ).scalar_one_or_none()


async def create_uploaded_track_for_artist(
    db: Session,
    *,
    artist: Artist,
    title: str,
    album_title: str,
    genre_name: str,
    year: int,
    gradient: int,
    track_number: int,
    audio_file: UploadFile,
    cover_file: UploadFile | None,
    unique_media_keys: bool = False,
) -> Track:
    normalized_title = normalize_required_text(title, "Title")
    normalized_album_title = normalize_required_text(album_title, "Album title")
    normalized_genre_name = normalize_required_text(genre_name, "Genre name")
    validate_admin_numeric_inputs(year, gradient, track_number)
    validate_audio_upload(audio_file)
    if cover_file is not None:
        validate_image_upload(cover_file, "Cover file")

    audio_bytes = await read_upload_bytes(audio_file, "Audio file")
    duration_sec = detect_upload_duration(audio_file, audio_bytes)

    genre = get_or_create_genre(db, normalized_genre_name, gradient)
    album = get_or_create_album(db, normalized_album_title, artist.id, year, gradient)
    ensure_track_not_duplicate(db, normalized_title, artist.id)

    track_slug = sanitize_slug(f"{artist.name}-{normalized_album_title}-{normalized_title}")
    if unique_media_keys:
        track_slug = unique_upload_slug(track_slug)
    audio_key = upload_media_asset(
        "audio/uploads",
        track_slug,
        audio_file.filename,
        audio_bytes,
        audio_file.content_type,
        ".bin",
    )

    cover_key = None
    if cover_file is not None:
        cover_bytes = await read_upload_bytes(cover_file, "Cover file")
        cover_key = upload_media_asset(
            "covers/uploads",
            track_slug,
            cover_file.filename,
            cover_bytes,
            cover_file.content_type,
            ".jpg",
        )

    apply_album_artwork(album, artist, cover_key)

    return create_track_record(
        db,
        title=normalized_title,
        duration_sec=duration_sec,
        gradient=gradient,
        audio_path=audio_key,
        cover_path=cover_key,
        track_number=track_number,
        artist_id=artist.id,
        album_id=album.id,
        genre_id=genre.id,
    )


async def create_uploaded_album_for_artist(
    db: Session,
    *,
    artist: Artist,
    album_title: str,
    genre_name: str,
    year: int,
    gradient: int,
    manifest: str,
    album_cover_file: UploadFile,
    audio_files: list[UploadFile],
    track_cover_files: list[UploadFile],
    unique_media_keys: bool = False,
) -> list[int]:
    normalized_album_title = normalize_required_text(album_title, "Album title")
    normalized_genre_name = normalize_required_text(genre_name, "Genre name")
    validate_admin_numeric_inputs(year, gradient)
    parsed_manifest = parse_album_upload_manifest(manifest)
    if len(parsed_manifest.tracks) != len(audio_files):
        raise HTTPException(status_code=400, detail="Manifest tracks count must match audio_files count")
    if not audio_files:
        raise HTTPException(status_code=400, detail="Audio files are required")
    if len(audio_files) > MAX_ALBUM_AUDIO_FILES:
        raise HTTPException(status_code=400, detail=f"Album upload can contain up to {MAX_ALBUM_AUDIO_FILES} audio files")
    if len(track_cover_files) > MAX_ALBUM_TRACK_COVER_FILES:
        raise HTTPException(status_code=400, detail=f"Album upload can contain up to {MAX_ALBUM_TRACK_COVER_FILES} track cover files")

    audio_files_by_name = map_upload_files_by_filename(audio_files, "Audio file")
    track_cover_files_by_stem = map_upload_files_by_stem(track_cover_files, "Track cover file")
    validate_image_upload(album_cover_file, "Album cover file")
    for audio_upload in audio_files:
        validate_audio_upload(audio_upload)
    for track_cover_upload in track_cover_files:
        validate_image_upload(track_cover_upload, "Track cover file")
    album_cover_bytes = await read_upload_bytes(album_cover_file, "Album cover file")

    genre = get_or_create_genre(db, normalized_genre_name, gradient)
    album = get_or_create_album(db, normalized_album_title, artist.id, year, gradient)

    seen_batch_titles: set[str] = set()
    matched_cover_stems: set[str] = set()
    prepared_tracks: list[dict[str, object]] = []

    for track_payload in parsed_manifest.tracks:
        normalized_title = normalize_required_text(track_payload.title, "Track title")
        validate_admin_numeric_inputs(year, gradient, track_payload.trackNumber)
        batch_key = normalized_title.casefold()
        if batch_key in seen_batch_titles:
            raise HTTPException(status_code=409, detail=f"Duplicate track title in album import: {normalized_title}")
        seen_batch_titles.add(batch_key)

        audio_file_name = normalize_filename(track_payload.clientFileName, "Manifest track")
        audio_upload = audio_files_by_name.get(audio_file_name.casefold())
        if audio_upload is None:
            raise HTTPException(status_code=400, detail=f"Audio file not provided for manifest entry: {audio_file_name}")

        ensure_track_not_duplicate(db, normalized_title, artist.id)

        audio_bytes = await read_upload_bytes(audio_upload, f"Audio file {audio_file_name}")
        duration_sec = detect_upload_duration(audio_upload, audio_bytes)

        track_stem = normalize_file_stem(audio_file_name, "Manifest track")
        track_cover_upload = track_cover_files_by_stem.get(track_stem)
        if track_cover_upload is not None:
            matched_cover_stems.add(track_stem)

        prepared_tracks.append(
            {
                "title": normalized_title,
                "track_number": track_payload.trackNumber,
                "audio_upload": audio_upload,
                "audio_bytes": audio_bytes,
                "duration_sec": duration_sec,
                "cover_upload": track_cover_upload,
            }
        )

    unmatched_track_covers = sorted(set(track_cover_files_by_stem) - matched_cover_stems)
    if unmatched_track_covers:
        raise HTTPException(
            status_code=400,
            detail=f"Track cover files do not match any audio file: {', '.join(unmatched_track_covers)}",
        )

    album_slug = sanitize_slug(f"{artist.name}-{normalized_album_title}")
    if unique_media_keys:
        album_slug = unique_upload_slug(album_slug)
    album_cover_key = upload_media_asset(
        "covers/albums/uploads",
        album_slug,
        album_cover_file.filename,
        album_cover_bytes,
        album_cover_file.content_type,
        ".jpg",
    )
    apply_album_artwork(album, artist, album_cover_key)

    created_track_ids: list[int] = []
    for prepared_track in prepared_tracks:
        track_title = prepared_track["title"]
        track_slug = sanitize_slug(f"{artist.name}-{normalized_album_title}-{track_title}")
        if unique_media_keys:
            track_slug = unique_upload_slug(track_slug)

        audio_upload = prepared_track["audio_upload"]
        audio_key = upload_media_asset(
            "audio/uploads",
            track_slug,
            audio_upload.filename,
            prepared_track["audio_bytes"],
            audio_upload.content_type,
            ".bin",
        )

        track_cover_upload = prepared_track["cover_upload"]
        track_cover_key = None
        if track_cover_upload is not None:
            track_cover_bytes = await read_upload_bytes(track_cover_upload, "Track cover file")
            track_cover_key = upload_media_asset(
                "covers/tracks/uploads",
                track_slug,
                track_cover_upload.filename,
                track_cover_bytes,
                track_cover_upload.content_type,
                ".jpg",
            )

        created_track = create_track_record(
            db,
            title=track_title,
            duration_sec=prepared_track["duration_sec"],
            gradient=gradient,
            audio_path=audio_key,
            cover_path=track_cover_key,
            track_number=prepared_track["track_number"],
            artist_id=artist.id,
            album_id=album.id,
            genre_id=genre.id,
        )
        created_track_ids.append(created_track.id)

    return created_track_ids


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_seed_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    lifespan=lifespan,
    docs_url="/api/docs/music",
    openapi_url="/api/docs/music/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/genres", response_model=list[GenreResponse])
def list_genres(db: Session = Depends(get_db)):
    genres = db.execute(select(Genre).order_by(Genre.name)).scalars().all()
    return [GenreResponse(id=genre.id, name=genre.name, gradient=genre.gradient) for genre in genres]


@app.get("/artists", response_model=list[ArtistResponse])
def list_artists(limit: int = 20, db: Session = Depends(get_db)):
    artists = db.execute(select(Artist).order_by(Artist.followers.desc()).limit(limit)).scalars().all()
    return [to_artist_response(artist) for artist in artists]


@app.get("/artists/{artist_id}", response_model=ArtistResponse)
def get_artist(artist_id: int, db: Session = Depends(get_db)):
    artist = db.get(Artist, artist_id)
    if artist is None:
        raise HTTPException(status_code=404, detail="Artist not found")
    return to_artist_response(artist)


@app.get("/albums", response_model=list[AlbumResponse])
def list_albums(artist_id: int | None = None, limit: int = 30, db: Session = Depends(get_db)):
    stmt = select(Album).options(joinedload(Album.artist)).order_by(Album.year.desc(), Album.id.desc()).limit(limit)
    if artist_id:
        stmt = stmt.where(Album.artist_id == artist_id)
    albums = db.execute(stmt).scalars().all()
    return [to_album_response(album) for album in albums]


@app.get("/albums/{album_id}", response_model=AlbumResponse)
def get_album(album_id: int, db: Session = Depends(get_db)):
    album = db.execute(select(Album).options(joinedload(Album.artist)).where(Album.id == album_id)).scalar_one_or_none()
    if album is None:
        raise HTTPException(status_code=404, detail="Album not found")
    return to_album_response(album)


@app.get("/tracks", response_model=list[TrackResponse])
def list_tracks(
    limit: int = 100,
    genre: str | None = None,
    artist_id: int | None = None,
    album_id: int | None = None,
    ids: str | None = None,
    q: str | None = None,
    sort: str = Query(default="popular", pattern="^(popular|title|latest)$"),
    db: Session = Depends(get_db),
):
    parsed_ids = [int(item) for item in ids.split(",")] if ids else None
    stmt = (
        select(Track)
        .join(Track.artist)
        .join(Track.album)
        .join(Track.genre)
        .options(*track_load_options())
    )
    stmt = apply_track_filters(stmt, genre, artist_id, album_id, None, parsed_ids, q)
    if sort == "title":
        stmt = stmt.order_by(Track.title.asc())
    elif sort == "latest":
        stmt = stmt.order_by(Track.id.desc())
    else:
        stmt = stmt.order_by(Track.plays_count.desc(), Track.id.asc())
    tracks = db.execute(stmt.limit(limit)).scalars().all()
    return [to_track_response(track) for track in tracks]


@app.get("/tracks/{track_id}", response_model=TrackResponse)
def get_track(track_id: int, db: Session = Depends(get_db)):
    track = db.execute(
        select(Track)
        .options(*track_load_options())
        .where(Track.id == track_id)
    ).scalar_one_or_none()
    if track is None:
        raise HTTPException(status_code=404, detail="Track not found")
    return to_track_response(track)


@app.get("/home", response_model=HomeResponse)
def get_home(db: Session = Depends(get_db)):
    top_tracks = db.execute(
        select(Track)
        .options(*track_load_options())
        .order_by(Track.plays_count.desc())
        .limit(8)
    ).scalars().all()
    featured_albums = db.execute(select(Album).options(joinedload(Album.artist)).order_by(Album.year.desc(), Album.id.desc()).limit(5)).scalars().all()
    genres = db.execute(select(Genre).order_by(Genre.id)).scalars().all()
    artists = db.execute(select(Artist).order_by(Artist.followers.desc()).limit(6)).scalars().all()
    return HomeResponse(
        topTracks=[to_track_response(track) for track in top_tracks],
        featuredAlbums=[to_album_response(album) for album in featured_albums],
        genres=[GenreResponse(id=genre.id, name=genre.name, gradient=genre.gradient) for genre in genres],
        trendingArtists=[to_artist_response(artist) for artist in artists],
    )


@app.get("/search", response_model=SearchResponse)
def search_music(q: str = Query(min_length=1), limit: int = 8, db: Session = Depends(get_db)):
    pattern = f"%{q.lower()}%"
    tracks = db.execute(
        select(Track)
        .join(Track.artist)
        .join(Track.album)
        .join(Track.genre)
        .options(*track_load_options())
        .where(or_(func.lower(Track.title).like(pattern), func.lower(Artist.name).like(pattern), func.lower(Album.title).like(pattern)))
        .order_by(Track.plays_count.desc())
        .limit(limit)
    ).scalars().all()
    albums = db.execute(
        select(Album)
        .join(Album.artist)
        .options(joinedload(Album.artist))
        .where(or_(func.lower(Album.title).like(pattern), func.lower(Artist.name).like(pattern)))
        .order_by(Album.year.desc())
        .limit(limit)
    ).scalars().all()
    artists = db.execute(
        select(Artist)
        .where(func.lower(Artist.name).like(pattern))
        .order_by(Artist.followers.desc())
        .limit(limit)
    ).scalars().all()
    return SearchResponse(
        tracks=[to_track_response(track) for track in tracks],
        albums=[to_album_response(album) for album in albums],
        artists=[to_artist_response(artist) for artist in artists],
    )


@app.get("/me/artist-application", response_model=ArtistApplicationResponse | None)
def get_my_artist_application(
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    application = get_latest_artist_application(db, current_user_id)
    return to_artist_application_response(application) if application else None


@app.post("/me/artist-application", response_model=ArtistApplicationResponse, status_code=status.HTTP_201_CREATED)
def create_my_artist_application(
    payload: ArtistApplicationCreateRequest,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    ensure_unique_artist_name(db, payload.artistName)
    active_application = db.execute(
        select(ArtistApplication)
        .where(
            ArtistApplication.user_id == current_user_id,
            ArtistApplication.status.in_(["pending", "approved"]),
        )
        .order_by(ArtistApplication.created_at.desc(), ArtistApplication.id.desc())
    ).scalars().first()
    if active_application is not None:
        raise HTTPException(status_code=409, detail="Artist application already exists")

    application = ArtistApplication(
        user_id=current_user_id,
        artist_name=payload.artistName,
        status="pending",
    )
    db.add(application)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Artist application already exists") from exc
    created_application = db.execute(
        select(ArtistApplication)
        .options(joinedload(ArtistApplication.artist))
        .where(ArtistApplication.id == application.id)
    ).scalar_one()
    return to_artist_application_response(created_application)


@app.get("/me/artist-profile", response_model=ArtistProfileResponse)
def get_my_artist_profile(
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    membership = get_artist_membership(db, current_user_id)
    if membership is None:
        raise HTTPException(status_code=404, detail="Artist profile not found")
    return to_artist_profile_response(membership)


@app.post("/me/artist/upload-track", response_model=TrackResponse, status_code=status.HTTP_201_CREATED)
async def upload_artist_track(
    title: str = Form(...),
    album_title: str = Form(...),
    genre_name: str = Form(...),
    year: int = Form(...),
    gradient: int = Form(0),
    track_number: int = Form(1),
    audio_file: UploadFile = File(...),
    cover_file: UploadFile | None = File(default=None),
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    membership = get_artist_membership(db, current_user_id)
    if membership is None:
        raise HTTPException(status_code=403, detail="Artist access is required")

    track = await create_uploaded_track_for_artist(
        db,
        artist=membership.artist,
        title=title,
        album_title=album_title,
        genre_name=genre_name,
        year=year,
        gradient=gradient,
        track_number=track_number,
        audio_file=audio_file,
        cover_file=cover_file,
        unique_media_keys=True,
    )
    sync_track_sequence(db)
    db.commit()

    created_track = db.execute(
        select(Track)
        .options(*track_load_options())
        .where(Track.id == track.id)
    ).scalar_one()
    return to_track_response(created_track)


@app.post("/me/artist/upload-album", response_model=list[TrackResponse], status_code=status.HTTP_201_CREATED)
async def upload_artist_album(
    album_title: str = Form(...),
    genre_name: str = Form(...),
    year: int = Form(...),
    gradient: int = Form(0),
    manifest: str = Form(...),
    album_cover_file: UploadFile = File(...),
    audio_files: list[UploadFile] = File(...),
    track_cover_files: list[UploadFile] = File(default=[]),
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    membership = get_artist_membership(db, current_user_id)
    if membership is None:
        raise HTTPException(status_code=403, detail="Artist access is required")

    created_track_ids = await create_uploaded_album_for_artist(
        db,
        artist=membership.artist,
        album_title=album_title,
        genre_name=genre_name,
        year=year,
        gradient=gradient,
        manifest=manifest,
        album_cover_file=album_cover_file,
        audio_files=audio_files,
        track_cover_files=track_cover_files,
        unique_media_keys=True,
    )
    sync_track_sequence(db)
    db.commit()

    created_tracks = db.execute(
        select(Track)
        .options(*track_load_options())
        .where(Track.id.in_(created_track_ids))
        .order_by(Track.track_number.asc(), Track.id.asc())
    ).scalars().all()
    return [to_track_response(track) for track in created_tracks]


@app.get("/admin/overview", response_model=AdminOverviewResponse, dependencies=[Depends(require_admin_token)])
def get_admin_overview(db: Session = Depends(get_db)):
    recent_tracks = db.execute(
        select(Track)
        .options(*track_load_options())
        .order_by(Track.id.desc())
        .limit(6)
    ).scalars().all()
    return AdminOverviewResponse(
        trackCount=db.scalar(select(func.count(Track.id))) or 0,
        albumCount=db.scalar(select(func.count(Album.id))) or 0,
        artistCount=db.scalar(select(func.count(Artist.id))) or 0,
        genreCount=db.scalar(select(func.count(Genre.id))) or 0,
        recentTracks=[to_admin_track_response(track) for track in recent_tracks],
    )


@app.get("/admin/options", response_model=AdminCatalogOptionsResponse, dependencies=[Depends(require_admin_token)])
def get_admin_options(db: Session = Depends(get_db)):
    genre_rows = db.execute(
        select(
            Genre,
            select(func.count(Track.id)).where(Track.genre_id == Genre.id).scalar_subquery().label("track_count"),
        ).order_by(Genre.name)
    ).all()
    artist_rows = db.execute(
        select(
            Artist,
            select(func.count(Album.id)).where(Album.artist_id == Artist.id).scalar_subquery().label("album_count"),
            select(func.count(Track.id)).where(Track.artist_id == Artist.id).scalar_subquery().label("track_count"),
        ).order_by(Artist.name)
    ).all()
    album_rows = db.execute(
        select(
            Album,
            select(func.count(Track.id)).where(Track.album_id == Album.id).scalar_subquery().label("track_count"),
        )
        .options(joinedload(Album.artist))
        .order_by(Album.title, Album.id)
    ).all()
    return AdminCatalogOptionsResponse(
        genres=[to_admin_genre_option(genre, track_count) for genre, track_count in genre_rows],
        artists=[to_admin_artist_option(artist, album_count, track_count) for artist, album_count, track_count in artist_rows],
        albums=[to_admin_album_option(album, track_count) for album, track_count in album_rows],
    )


@app.get("/admin/audio-analysis/overview", response_model=AudioAnalysisOverviewResponse, dependencies=[Depends(require_admin_token)])
def get_audio_analysis_overview(db: Session = Depends(get_db)):
    track_count = db.scalar(select(func.count(Track.id))) or 0
    analyzed_count = db.scalar(select(func.count(TrackAudioFeatures.id)).where(TrackAudioFeatures.error.is_(None))) or 0
    failed_count = db.scalar(select(func.count(TrackAudioFeatures.id)).where(TrackAudioFeatures.error.is_not(None))) or 0
    return AudioAnalysisOverviewResponse(
        trackCount=track_count,
        analyzedCount=analyzed_count,
        missingCount=max(0, track_count - analyzed_count - failed_count),
        failedCount=failed_count,
    )


@app.post("/admin/tracks/{track_id}/analyze-audio", response_model=TrackAudioFeaturesResponse, dependencies=[Depends(require_admin_token)])
def analyze_admin_track_audio(track_id: int, force: bool = False, db: Session = Depends(get_db)):
    track = db.execute(
        select(Track)
        .options(*track_load_options())
        .where(Track.id == track_id)
    ).scalar_one_or_none()
    if track is None:
        raise HTTPException(status_code=404, detail="Track not found")
    if track.audio_features is not None and track.audio_features.error is None and not force:
        return to_audio_features_response(track.audio_features)

    try:
        payload = request_audio_analysis(track)
    except HTTPException as exc:
        features = upsert_audio_features(db, track, {}, error=str(exc.detail))
        db.commit()
        db.refresh(features)
        raise

    features = upsert_audio_features(db, track, payload)
    db.commit()
    db.refresh(features)
    return to_audio_features_response(features)


@app.get("/admin/artist-applications", response_model=list[ArtistApplicationResponse], dependencies=[Depends(require_admin_token)])
def list_admin_artist_applications(status_filter: str = Query(default="pending", alias="status"), db: Session = Depends(get_db)):
    normalized_status = status_filter.strip().lower()
    if normalized_status not in ARTIST_APPLICATION_STATUSES and normalized_status != "all":
        raise HTTPException(status_code=400, detail="Invalid application status")
    stmt = select(ArtistApplication).options(joinedload(ArtistApplication.artist)).order_by(
        ArtistApplication.created_at.desc(),
        ArtistApplication.id.desc(),
    )
    if normalized_status != "all":
        stmt = stmt.where(ArtistApplication.status == normalized_status)
    applications = db.execute(stmt).scalars().all()
    return [to_artist_application_response(application) for application in applications]


@app.patch(
    "/admin/artist-applications/{application_id}",
    response_model=ArtistApplicationResponse,
    dependencies=[Depends(require_admin_token)],
)
def review_admin_artist_application(
    application_id: int,
    payload: AdminArtistApplicationReviewRequest,
    db: Session = Depends(get_db),
):
    application = db.execute(
        select(ArtistApplication)
        .options(joinedload(ArtistApplication.artist))
        .where(ArtistApplication.id == application_id)
    ).scalar_one_or_none()
    if application is None:
        raise HTTPException(status_code=404, detail="Artist application not found")
    if application.status != "pending":
        raise HTTPException(status_code=409, detail="Artist application has already been reviewed")

    if payload.action == "reject":
        application.status = "rejected"
        application.admin_note = payload.adminNote
        application.reviewed_at = datetime.utcnow()
        db.commit()
        db.refresh(application)
        return to_artist_application_response(application)

    if payload.artistId:
        raise HTTPException(status_code=400, detail="Linking existing artists is not supported for artist applications")
    ensure_unique_artist_name(db, application.artist_name)
    artist = Artist(name=application.artist_name, gradient=0)
    db.add(artist)
    db.flush()

    existing_membership = db.execute(
        select(ArtistMembership).where(
            ArtistMembership.user_id == application.user_id,
            ArtistMembership.artist_id == artist.id,
        )
    ).scalar_one_or_none()
    if existing_membership is None:
        db.add(ArtistMembership(user_id=application.user_id, artist_id=artist.id, role="owner"))

    application.status = "approved"
    application.artist_id = artist.id
    application.admin_note = payload.adminNote
    application.reviewed_at = datetime.utcnow()
    db.commit()

    reviewed_application = db.execute(
        select(ArtistApplication)
        .options(joinedload(ArtistApplication.artist))
        .where(ArtistApplication.id == application.id)
    ).scalar_one()
    return to_artist_application_response(reviewed_application)


@app.get("/admin/tracks", response_model=AdminTrackListResponse, dependencies=[Depends(require_admin_token)])
def list_admin_tracks(
    limit: int = 100,
    offset: int = 0,
    q: str | None = None,
    artist_id: int | None = None,
    album_id: int | None = None,
    genre: str | None = None,
    year: int | None = None,
    db: Session = Depends(get_db),
):
    stmt = (
        select(Track)
        .join(Track.artist)
        .join(Track.album)
        .join(Track.genre)
        .options(*track_load_options())
    )
    stmt = apply_track_filters(stmt, genre, artist_id, album_id, year, None, q)
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    tracks = db.execute(stmt.order_by(Track.id.desc()).offset(offset).limit(limit)).scalars().all()
    return AdminTrackListResponse(
        items=[to_admin_track_response(track) for track in tracks],
        total=total,
        limit=limit,
        offset=offset,
    )


@app.patch("/admin/genres/{genre_id}", response_model=AdminGenreOption, dependencies=[Depends(require_admin_token)])
def update_admin_genre(genre_id: int, payload: AdminGenreUpdateRequest, db: Session = Depends(get_db)):
    genre = db.get(Genre, genre_id)
    if genre is None:
        raise HTTPException(status_code=404, detail="Genre not found")

    ensure_unique_genre_name(db, payload.name, exclude_genre_id=genre_id)
    genre.name = payload.name
    genre.gradient = payload.gradient
    db.commit()

    track_count = db.scalar(select(func.count(Track.id)).where(Track.genre_id == genre_id)) or 0
    return to_admin_genre_option(genre, track_count)


@app.delete("/admin/genres/{genre_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin_token)])
def delete_admin_genre(genre_id: int, db: Session = Depends(get_db)):
    genre = db.get(Genre, genre_id)
    if genre is None:
        raise HTTPException(status_code=404, detail="Genre not found")
    track_count = db.scalar(select(func.count(Track.id)).where(Track.genre_id == genre_id)) or 0
    if track_count:
        raise HTTPException(status_code=409, detail="Genre still has tracks in the catalog")
    db.delete(genre)
    db.commit()


@app.patch("/admin/artists/{artist_id}", response_model=AdminArtistOption, dependencies=[Depends(require_admin_token)])
def update_admin_artist(artist_id: int, payload: AdminArtistUpdateRequest, db: Session = Depends(get_db)):
    artist = db.get(Artist, artist_id)
    if artist is None:
        raise HTTPException(status_code=404, detail="Artist not found")

    ensure_unique_artist_name(db, payload.name, exclude_artist_id=artist_id)
    artist.name = payload.name
    artist.gradient = payload.gradient
    artist.followers = payload.followersCount
    artist.bio = payload.bio
    db.commit()

    album_count = db.scalar(select(func.count(Album.id)).where(Album.artist_id == artist_id)) or 0
    track_count = db.scalar(select(func.count(Track.id)).where(Track.artist_id == artist_id)) or 0
    return to_admin_artist_option(artist, album_count, track_count)


@app.delete("/admin/artists/{artist_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin_token)])
def delete_admin_artist(artist_id: int, db: Session = Depends(get_db)):
    artist = db.get(Artist, artist_id)
    if artist is None:
        raise HTTPException(status_code=404, detail="Artist not found")

    album_count = db.scalar(select(func.count(Album.id)).where(Album.artist_id == artist_id)) or 0
    track_count = db.scalar(select(func.count(Track.id)).where(Track.artist_id == artist_id)) or 0
    if album_count or track_count:
        raise HTTPException(status_code=409, detail="Artist still has albums or tracks in the catalog")
    membership_count = db.scalar(select(func.count(ArtistMembership.id)).where(ArtistMembership.artist_id == artist_id)) or 0
    application_count = db.scalar(select(func.count(ArtistApplication.id)).where(ArtistApplication.artist_id == artist_id)) or 0
    if membership_count or application_count:
        raise HTTPException(status_code=409, detail="Artist still has artist portal ownership records")
    db.delete(artist)
    db.commit()


@app.patch("/admin/albums/{album_id}", response_model=AdminAlbumOption, dependencies=[Depends(require_admin_token)])
def update_admin_album(album_id: int, payload: AdminAlbumUpdateRequest, db: Session = Depends(get_db)):
    album = db.execute(select(Album).options(joinedload(Album.artist)).where(Album.id == album_id)).scalar_one_or_none()
    if album is None:
        raise HTTPException(status_code=404, detail="Album not found")

    target_artist = db.get(Artist, payload.artistId)
    if target_artist is None:
        raise HTTPException(status_code=404, detail="Artist not found")

    old_artist_id = album.artist_id
    ensure_unique_album_title_for_artist(db, payload.title, payload.artistId, exclude_album_id=album_id)

    album.title = payload.title
    album.artist_id = payload.artistId
    album.year = payload.year
    album.gradient = payload.gradient
    if target_artist.cover_path is None and album.cover_path:
        target_artist.cover_path = album.cover_path

    cleanup_orphan_catalog_entities(db, artist_ids={old_artist_id})
    db.commit()

    refreshed_album = db.execute(select(Album).options(joinedload(Album.artist)).where(Album.id == album_id)).scalar_one()
    track_count = db.scalar(select(func.count(Track.id)).where(Track.album_id == album_id)) or 0
    return to_admin_album_option(refreshed_album, track_count)


@app.delete("/admin/albums/{album_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin_token)])
def delete_admin_album(album_id: int, db: Session = Depends(get_db)):
    album = db.get(Album, album_id)
    if album is None:
        raise HTTPException(status_code=404, detail="Album not found")

    track_count = db.scalar(select(func.count(Track.id)).where(Track.album_id == album_id)) or 0
    if track_count:
        raise HTTPException(status_code=409, detail="Album still has tracks in the catalog")

    artist_id = album.artist_id
    db.delete(album)
    cleanup_orphan_catalog_entities(db, artist_ids={artist_id})
    db.commit()


@app.patch("/admin/tracks/{track_id}", response_model=AdminTrackResponse, dependencies=[Depends(require_admin_token)])
def update_admin_track(track_id: int, payload: AdminTrackUpdateRequest, db: Session = Depends(get_db)):
    track = db.execute(
        select(Track)
        .options(*track_load_options())
        .where(Track.id == track_id)
    ).scalar_one_or_none()
    if track is None:
        raise HTTPException(status_code=404, detail="Track not found")

    old_album_id = track.album_id
    old_artist_id = track.artist_id
    old_genre_id = track.genre_id

    genre = get_or_create_genre(db, payload.genreName, payload.gradient)
    artist = get_or_create_artist(db, payload.artistName, payload.gradient)
    ensure_track_not_duplicate(db, payload.title, artist.id, exclude_track_id=track_id)
    album = get_or_create_album(db, payload.albumTitle, artist.id, payload.year, payload.gradient)

    if track.cover_path and album.cover_path is None:
        album.cover_path = track.cover_path
    if artist.cover_path is None:
        artist.cover_path = track.cover_path or album.cover_path

    track.title = payload.title
    track.gradient = payload.gradient
    track.track_number = payload.trackNumber
    track.artist_id = artist.id
    track.album_id = album.id
    track.genre_id = genre.id

    cleanup_orphan_catalog_entities(
        db,
        album_ids={old_album_id},
        artist_ids={old_artist_id},
        genre_ids={old_genre_id},
    )
    db.commit()

    updated_track = db.execute(
        select(Track)
        .options(*track_load_options())
        .where(Track.id == track_id)
    ).scalar_one()
    return to_admin_track_response(updated_track)


@app.delete("/admin/tracks/{track_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_admin_token)])
def delete_admin_track(track_id: int, db: Session = Depends(get_db)):
    track = db.get(Track, track_id)
    if track is None:
        raise HTTPException(status_code=404, detail="Track not found")
    album_id = track.album_id
    artist_id = track.artist_id
    genre_id = track.genre_id
    db.execute(delete(Track).where(Track.id == track_id))
    cleanup_orphan_catalog_entities(db, album_ids={album_id}, artist_ids={artist_id}, genre_ids={genre_id})
    db.commit()


@app.post("/admin/upload-track", response_model=TrackResponse, status_code=status.HTTP_201_CREATED)
async def upload_track(
    title: str = Form(...),
    artist_name: str = Form(...),
    album_title: str = Form(...),
    genre_name: str = Form(...),
    year: int = Form(...),
    gradient: int = Form(0),
    track_number: int = Form(1),
    audio_file: UploadFile = File(...),
    cover_file: UploadFile | None = File(default=None),
    _admin: None = Depends(require_admin_token),
    db: Session = Depends(get_db),
):
    normalized_artist_name = normalize_required_text(artist_name, "Artist name")
    artist = get_or_create_artist(db, normalized_artist_name, gradient)
    track = await create_uploaded_track_for_artist(
        db,
        artist=artist,
        title=title,
        album_title=album_title,
        genre_name=genre_name,
        year=year,
        gradient=gradient,
        track_number=track_number,
        audio_file=audio_file,
        cover_file=cover_file,
    )
    sync_track_sequence(db)
    db.commit()

    created_track = db.execute(
        select(Track)
        .options(*track_load_options())
        .where(Track.id == track.id)
    ).scalar_one()
    return to_track_response(created_track)


@app.post("/admin/upload-album", response_model=list[TrackResponse], status_code=status.HTTP_201_CREATED)
async def upload_album(
    artist_name: str = Form(...),
    album_title: str = Form(...),
    genre_name: str = Form(...),
    year: int = Form(...),
    gradient: int = Form(0),
    manifest: str = Form(...),
    album_cover_file: UploadFile = File(...),
    audio_files: list[UploadFile] = File(...),
    track_cover_files: list[UploadFile] = File(default=[]),
    _admin: None = Depends(require_admin_token),
    db: Session = Depends(get_db),
):
    normalized_artist_name = normalize_required_text(artist_name, "Artist name")
    artist = get_or_create_artist(db, normalized_artist_name, gradient)
    created_track_ids = await create_uploaded_album_for_artist(
        db,
        artist=artist,
        album_title=album_title,
        genre_name=genre_name,
        year=year,
        gradient=gradient,
        manifest=manifest,
        album_cover_file=album_cover_file,
        audio_files=audio_files,
        track_cover_files=track_cover_files,
    )

    sync_track_sequence(db)
    db.commit()

    created_tracks = db.execute(
        select(Track)
        .options(*track_load_options())
        .where(Track.id.in_(created_track_ids))
        .order_by(Track.track_number.asc(), Track.id.asc())
    ).scalars().all()
    return [to_track_response(track) for track in created_tracks]
