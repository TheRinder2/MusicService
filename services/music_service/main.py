from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import Select, func, or_, select, text
from sqlalchemy.orm import Session, joinedload

from config import settings
from database import Base, SessionLocal, engine, get_db
from media import detect_audio_duration, sanitize_slug, upload_binary
from models import Album, Artist, Genre, Track
from schemas import AlbumResponse, ArtistResponse, GenreResponse, HomeResponse, SearchResponse, TrackResponse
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


def apply_track_filters(stmt: Select, genre: str | None, artist_id: int | None, album_id: int | None, ids: list[int] | None, q: str | None):
    if genre:
        stmt = stmt.where(Genre.name == genre)
    if artist_id:
        stmt = stmt.where(Track.artist_id == artist_id)
    if album_id:
        stmt = stmt.where(Track.album_id == album_id)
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
    stmt = apply_track_filters(stmt, genre, artist_id, album_id, parsed_ids, q)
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


@app.post("/admin/upload-track", response_model=TrackResponse, status_code=status.HTTP_201_CREATED)
async def upload_track(
    title: str = Form(...),
    artist_name: str = Form(...),
    album_title: str = Form(...),
    genre_name: str = Form(...),
    year: int = Form(...),
    gradient: int = Form(0),
    plays_count: int = Form(0),
    track_number: int = Form(1),
    followers_count: int = Form(0),
    artist_bio: str | None = Form(default=None),
    audio_file: UploadFile = File(...),
    cover_file: UploadFile | None = File(default=None),
    _admin: None = Depends(require_admin_token),
    db: Session = Depends(get_db),
):
    audio_bytes = await audio_file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Audio file is empty")

    try:
        duration_sec = detect_audio_duration(audio_file.filename or "track.bin", audio_bytes)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to read audio metadata: {exc}") from exc

    artist = db.execute(select(Artist).where(Artist.name == artist_name)).scalar_one_or_none()
    if artist is None:
        artist = Artist(
            name=artist_name,
            followers=followers_count,
            gradient=gradient,
            bio=artist_bio,
            cover_path=None,
        )
        db.add(artist)
        db.flush()
    elif artist_bio and not artist.bio:
        artist.bio = artist_bio

    genre = db.execute(select(Genre).where(Genre.name == genre_name)).scalar_one_or_none()
    if genre is None:
        genre = Genre(name=genre_name, gradient=gradient)
        db.add(genre)
        db.flush()

    album = db.execute(
        select(Album)
        .where(Album.title == album_title, Album.artist_id == artist.id)
        .options(joinedload(Album.artist))
    ).scalar_one_or_none()
    if album is None:
        album = Album(
            title=album_title,
            year=year,
            gradient=gradient,
            cover_path=None,
            artist_id=artist.id,
        )
        db.add(album)
        db.flush()

    track_slug = sanitize_slug(f"{artist_name}-{album_title}-{title}")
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
        title=title,
        duration_sec=duration_sec,
        plays_count=plays_count,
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
