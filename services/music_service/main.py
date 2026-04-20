from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import Select, delete, func, or_, select, text
from sqlalchemy.orm import Session, joinedload

from config import settings
from database import Base, SessionLocal, engine, get_db
from media import detect_audio_duration, sanitize_slug, upload_binary
from models import Album, Artist, Genre, Track
from schemas import (
    AdminAlbumOption,
    AdminAlbumUpdateRequest,
    AdminArtistOption,
    AdminArtistUpdateRequest,
    AdminCatalogOptionsResponse,
    AdminGenreOption,
    AdminGenreUpdateRequest,
    AdminOverviewResponse,
    AdminTrackListResponse,
    AdminTrackResponse,
    AdminTrackUpdateRequest,
    AlbumResponse,
    ArtistResponse,
    GenreResponse,
    HomeResponse,
    SearchResponse,
    TrackResponse,
)
from seed import ensure_seed_data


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


def normalize_required_text(value: str, field_name: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise HTTPException(status_code=400, detail=f"{field_name} cannot be empty")
    return normalized


def validate_admin_numeric_inputs(year: int, gradient: int, track_number: int) -> None:
    if not 1900 <= year <= 2100:
        raise HTTPException(status_code=400, detail="Year must be between 1900 and 2100")
    if not 0 <= gradient <= 11:
        raise HTTPException(status_code=400, detail="Gradient must be between 0 and 11")
    if not 1 <= track_number <= 999:
        raise HTTPException(status_code=400, detail="Track number must be between 1 and 999")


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
    db.execute(text("SELECT setval('tracks_id_seq', COALESCE((SELECT MAX(id) FROM tracks), 1))"))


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
    allow_origins=settings.allowed_origins.split(","),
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
        .options(joinedload(Track.artist), joinedload(Track.album), joinedload(Track.genre))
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
        .options(joinedload(Track.artist), joinedload(Track.album), joinedload(Track.genre))
        .where(Track.id == track_id)
    ).scalar_one_or_none()
    if track is None:
        raise HTTPException(status_code=404, detail="Track not found")
    return to_track_response(track)


@app.get("/home", response_model=HomeResponse)
def get_home(db: Session = Depends(get_db)):
    top_tracks = db.execute(
        select(Track)
        .options(joinedload(Track.artist), joinedload(Track.album), joinedload(Track.genre))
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
        .options(joinedload(Track.artist), joinedload(Track.album), joinedload(Track.genre))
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


@app.get("/admin/overview", response_model=AdminOverviewResponse, dependencies=[Depends(require_admin_token)])
def get_admin_overview(db: Session = Depends(get_db)):
    recent_tracks = db.execute(
        select(Track)
        .options(joinedload(Track.artist), joinedload(Track.album), joinedload(Track.genre))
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
        .options(joinedload(Track.artist), joinedload(Track.album), joinedload(Track.genre))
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
        .options(joinedload(Track.artist), joinedload(Track.album), joinedload(Track.genre))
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
        .options(joinedload(Track.artist), joinedload(Track.album), joinedload(Track.genre))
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
    normalized_title = normalize_required_text(title, "Title")
    normalized_artist_name = normalize_required_text(artist_name, "Artist name")
    normalized_album_title = normalize_required_text(album_title, "Album title")
    normalized_genre_name = normalize_required_text(genre_name, "Genre name")
    validate_admin_numeric_inputs(year, gradient, track_number)

    audio_bytes = await audio_file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Audio file is empty")

    try:
        duration_sec = detect_audio_duration(audio_file.filename or "track.bin", audio_bytes)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to read audio metadata: {exc}") from exc

    artist = get_or_create_artist(db, normalized_artist_name, gradient)
    ensure_track_not_duplicate(db, normalized_title, artist.id)
    genre = get_or_create_genre(db, normalized_genre_name, gradient)
    album = get_or_create_album(db, normalized_album_title, artist.id, year, gradient)

    track_slug = sanitize_slug(f"{normalized_artist_name}-{normalized_album_title}-{normalized_title}")
    audio_extension = Path(audio_file.filename or "track.bin").suffix or ".bin"
    cover_extension = Path(cover_file.filename).suffix if cover_file and cover_file.filename else ".jpg"

    audio_key = upload_binary(
        f"audio/uploads/{track_slug}{audio_extension}",
        audio_bytes,
        audio_file.content_type,
    )

    cover_key = None
    if cover_file is not None:
        cover_bytes = await cover_file.read()
        if cover_bytes:
            cover_key = upload_binary(
                f"covers/uploads/{track_slug}{cover_extension}",
                cover_bytes,
                cover_file.content_type,
            )

    if cover_key:
        album.cover_path = cover_key
        if artist.cover_path is None:
            artist.cover_path = cover_key

    track = Track(
        title=normalized_title,
        duration_sec=duration_sec,
        plays_count=0,
        gradient=gradient,
        audio_path=audio_key,
        cover_path=cover_key,
        track_number=track_number,
        artist_id=artist.id,
        album_id=album.id,
        genre_id=genre.id,
    )
    db.add(track)
    sync_track_sequence(db)
    db.commit()

    created_track = db.execute(
        select(Track)
        .options(joinedload(Track.artist), joinedload(Track.album), joinedload(Track.genre))
        .where(Track.id == track.id)
    ).scalar_one()
    return to_track_response(created_track)
