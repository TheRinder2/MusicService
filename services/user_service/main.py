from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from config import settings
from database import Base, engine, get_db
from models import FollowedArtist, HistoryItem, Interaction, LikedTrack, Playlist, PlaylistTrack, User
from schemas import (
    HistoryCreateRequest,
    HistoryEntryResponse,
    IdListResponse,
    InteractionCreateRequest,
    InteractionResponse,
    InternalUserSignalsResponse,
    LoginRequest,
    PlaylistCreateRequest,
    PlaylistResponse,
    PlaylistUpdateRequest,
    ProfileResponse,
    RegisterRequest,
    TokenResponse,
)
from security import create_access_token, get_current_user, hash_password, verify_password
from seed import ensure_seed_data


def to_profile(user: User) -> ProfileResponse:
    return ProfileResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        displayName=user.display_name,
        handle=f"@{user.username}",
        joinedYear=user.joined_year,
    )


def to_playlist(playlist: Playlist) -> PlaylistResponse:
    ordered_tracks = sorted(playlist.tracks, key=lambda item: item.position)
    return PlaylistResponse(
        id=playlist.id,
        name=playlist.name,
        description=playlist.description,
        gradient=playlist.gradient,
        trackCount=len(ordered_tracks),
        trackIds=[item.track_id for item in ordered_tracks],
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    from database import SessionLocal

    db = SessionLocal()
    try:
        ensure_seed_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    lifespan=lifespan,
    docs_url="/api/docs/users",
    openapi_url="/api/docs/users/openapi.json",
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


@app.post("/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    existing_user = db.execute(select(User).where((User.email == payload.email) | (User.username == payload.username))).scalar_one_or_none()
    if existing_user is not None:
        raise HTTPException(status_code=409, detail="User already exists")
    user = User(
        username=payload.username,
        email=payload.email,
        display_name=payload.displayName,
        password_hash=hash_password(payload.password),
        joined_year=2026,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return TokenResponse(accessToken=create_access_token(user))


@app.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.execute(select(User).where(User.email == payload.email)).scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return TokenResponse(accessToken=create_access_token(user))


@app.get("/me", response_model=ProfileResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return to_profile(current_user)


@app.get("/me/likes", response_model=IdListResponse)
def get_likes(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(select(LikedTrack.track_id).where(LikedTrack.user_id == current_user.id).order_by(LikedTrack.created_at.desc())).scalars().all()
    return IdListResponse(ids=rows)


@app.post("/me/likes/{track_id}", response_model=IdListResponse)
def add_like(track_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exists = db.execute(select(LikedTrack).where(LikedTrack.user_id == current_user.id, LikedTrack.track_id == track_id)).scalar_one_or_none()
    if exists is None:
        db.add(LikedTrack(user_id=current_user.id, track_id=track_id))
        db.add(Interaction(user_id=current_user.id, track_id=track_id, interaction_type="like", weight=5))
        db.commit()
    return get_likes(current_user=current_user, db=db)


@app.delete("/me/likes/{track_id}", response_model=IdListResponse)
def remove_like(track_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.execute(delete(LikedTrack).where(LikedTrack.user_id == current_user.id, LikedTrack.track_id == track_id))
    db.commit()
    return get_likes(current_user=current_user, db=db)


@app.get("/me/history", response_model=list[HistoryEntryResponse])
def get_history(limit: int = 20, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    history = db.execute(
        select(HistoryItem)
        .where(HistoryItem.user_id == current_user.id)
        .order_by(HistoryItem.played_at.desc())
        .limit(limit)
    ).scalars().all()
    return [HistoryEntryResponse(id=item.id, trackId=item.track_id, playedAt=item.played_at) for item in history]


@app.post("/me/history", response_model=list[HistoryEntryResponse], status_code=status.HTTP_201_CREATED)
def add_history(payload: HistoryCreateRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.add(HistoryItem(user_id=current_user.id, track_id=payload.trackId))
    db.add(Interaction(user_id=current_user.id, track_id=payload.trackId, interaction_type="play", weight=1))
    db.commit()
    return get_history(current_user=current_user, db=db)


@app.get("/me/follows", response_model=IdListResponse)
def get_follows(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    artist_ids = db.execute(
        select(FollowedArtist.artist_id).where(FollowedArtist.user_id == current_user.id).order_by(FollowedArtist.created_at.desc())
    ).scalars().all()
    return IdListResponse(ids=artist_ids)


@app.post("/me/follows/{artist_id}", response_model=IdListResponse)
def follow_artist(artist_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exists = db.execute(
        select(FollowedArtist).where(FollowedArtist.user_id == current_user.id, FollowedArtist.artist_id == artist_id)
    ).scalar_one_or_none()
    if exists is None:
        db.add(FollowedArtist(user_id=current_user.id, artist_id=artist_id))
        db.commit()
    return get_follows(current_user=current_user, db=db)


@app.delete("/me/follows/{artist_id}", response_model=IdListResponse)
def unfollow_artist(artist_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.execute(delete(FollowedArtist).where(FollowedArtist.user_id == current_user.id, FollowedArtist.artist_id == artist_id))
    db.commit()
    return get_follows(current_user=current_user, db=db)


@app.get("/me/playlists", response_model=list[PlaylistResponse])
def get_playlists(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    playlists = db.execute(
        select(Playlist)
        .options(selectinload(Playlist.tracks))
        .where(Playlist.user_id == current_user.id)
        .order_by(Playlist.created_at.asc())
    ).scalars().all()
    return [to_playlist(playlist) for playlist in playlists]


@app.post("/me/playlists", response_model=PlaylistResponse, status_code=status.HTTP_201_CREATED)
def create_playlist(payload: PlaylistCreateRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    playlist = Playlist(
        user_id=current_user.id,
        name=payload.name,
        description=payload.description,
        gradient=payload.gradient,
    )
    db.add(playlist)
    db.commit()
    db.refresh(playlist)
    return PlaylistResponse(id=playlist.id, name=playlist.name, description=playlist.description, gradient=playlist.gradient, trackCount=0, trackIds=[])


@app.patch("/me/playlists/{playlist_id}", response_model=PlaylistResponse)
def update_playlist(
    playlist_id: int,
    payload: PlaylistUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    playlist = db.execute(
        select(Playlist).options(selectinload(Playlist.tracks)).where(Playlist.id == playlist_id, Playlist.user_id == current_user.id)
    ).scalar_one_or_none()
    if playlist is None:
        raise HTTPException(status_code=404, detail="Playlist not found")
    for field_name, value in {
        "name": payload.name,
        "description": payload.description,
        "gradient": payload.gradient,
    }.items():
        if value is not None:
            setattr(playlist, field_name, value)
    db.commit()
    db.refresh(playlist)
    return to_playlist(playlist)


@app.delete("/me/playlists/{playlist_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_playlist(playlist_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    playlist = db.execute(select(Playlist).where(Playlist.id == playlist_id, Playlist.user_id == current_user.id)).scalar_one_or_none()
    if playlist is None:
        raise HTTPException(status_code=404, detail="Playlist not found")
    db.delete(playlist)
    db.commit()


@app.post("/me/playlists/{playlist_id}/tracks/{track_id}", response_model=PlaylistResponse)
def add_track_to_playlist(playlist_id: int, track_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    playlist = db.execute(
        select(Playlist).options(selectinload(Playlist.tracks)).where(Playlist.id == playlist_id, Playlist.user_id == current_user.id)
    ).scalar_one_or_none()
    if playlist is None:
        raise HTTPException(status_code=404, detail="Playlist not found")
    existing = next((item for item in playlist.tracks if item.track_id == track_id), None)
    if existing is None:
        position = (max((item.position for item in playlist.tracks), default=0) + 1)
        db.add(PlaylistTrack(playlist_id=playlist.id, track_id=track_id, position=position))
        db.commit()
        playlist = db.execute(
            select(Playlist).options(selectinload(Playlist.tracks)).where(Playlist.id == playlist_id, Playlist.user_id == current_user.id)
        ).scalar_one()
    return to_playlist(playlist)


@app.delete("/me/playlists/{playlist_id}/tracks/{track_id}", response_model=PlaylistResponse)
def remove_track_from_playlist(playlist_id: int, track_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    playlist = db.execute(
        select(Playlist).options(selectinload(Playlist.tracks)).where(Playlist.id == playlist_id, Playlist.user_id == current_user.id)
    ).scalar_one_or_none()
    if playlist is None:
        raise HTTPException(status_code=404, detail="Playlist not found")
    db.execute(delete(PlaylistTrack).where(PlaylistTrack.playlist_id == playlist_id, PlaylistTrack.track_id == track_id))
    db.commit()
    playlist = db.execute(
        select(Playlist).options(selectinload(Playlist.tracks)).where(Playlist.id == playlist_id, Playlist.user_id == current_user.id)
    ).scalar_one()
    return to_playlist(playlist)


@app.get("/me/interactions", response_model=list[InteractionResponse])
def get_interactions(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = db.execute(
        select(Interaction).where(Interaction.user_id == current_user.id).order_by(Interaction.created_at.desc())
    ).scalars().all()
    return [
        InteractionResponse(
            id=item.id,
            trackId=item.track_id,
            interactionType=item.interaction_type,
            weight=item.weight,
            createdAt=item.created_at,
        )
        for item in items
    ]


@app.post("/me/interactions", response_model=InteractionResponse, status_code=status.HTTP_201_CREATED)
def create_interaction(payload: InteractionCreateRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    interaction = Interaction(
        user_id=current_user.id,
        track_id=payload.trackId,
        interaction_type=payload.interactionType,
        weight=payload.weight,
    )
    db.add(interaction)
    db.commit()
    db.refresh(interaction)
    return InteractionResponse(
        id=interaction.id,
        trackId=interaction.track_id,
        interactionType=interaction.interaction_type,
        weight=interaction.weight,
        createdAt=interaction.created_at,
    )


@app.get("/internal/users/{user_id}/signals", response_model=InternalUserSignalsResponse)
def get_internal_user_signals(user_id: int, db: Session = Depends(get_db)):
    liked_track_ids = db.execute(select(LikedTrack.track_id).where(LikedTrack.user_id == user_id)).scalars().all()
    history_track_ids = db.execute(
        select(HistoryItem.track_id).where(HistoryItem.user_id == user_id).order_by(HistoryItem.played_at.desc()).limit(50)
    ).scalars().all()
    followed_artist_ids = db.execute(select(FollowedArtist.artist_id).where(FollowedArtist.user_id == user_id)).scalars().all()
    playlist_track_ids = db.execute(
        select(PlaylistTrack.track_id).join(Playlist, Playlist.id == PlaylistTrack.playlist_id).where(Playlist.user_id == user_id)
    ).scalars().all()
    return InternalUserSignalsResponse(
        userId=user_id,
        likedTrackIds=liked_track_ids,
        historyTrackIds=history_track_ids,
        followedArtistIds=followed_artist_ids,
        playlistTrackIds=playlist_track_ids,
    )
