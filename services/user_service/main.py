from contextlib import asynccontextmanager
from datetime import timedelta
import hmac
import logging

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session, selectinload

from config import settings
from database import Base, SessionLocal, engine, get_db
from mailer import mailer
from models import (
    AuthSession,
    FollowedArtist,
    HistoryItem,
    Interaction,
    LikedTrack,
    PasswordResetToken,
    Playlist,
    PlaylistTrack,
    User,
)
from schemas import (
    HistoryCreateRequest,
    HistoryEntryResponse,
    IdListResponse,
    InternalAccessTokenVerifyRequest,
    InternalAccessTokenVerifyResponse,
    InteractionCreateRequest,
    InteractionResponse,
    InternalMusicSignalsResetResponse,
    InternalUserSignalsResponse,
    LoginRequest,
    ChangePasswordRequest,
    MessageResponse,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    PasswordResetRequestResponse,
    PlaylistCreateRequest,
    PlaylistResponse,
    PlaylistUpdateRequest,
    ProfileResponse,
    RegisterRequest,
    TokenResponse,
)
from security import (
    build_reset_url,
    check_rate_limit,
    clear_csrf_cookie,
    clear_refresh_cookie,
    create_access_token,
    create_refresh_token,
    decode_token,
    enforce_csrf,
    generate_csrf_token,
    generate_password_reset_token,
    generate_token_id,
    get_client_ip,
    get_current_user,
    get_refresh_token_from_request,
    hash_password,
    hash_token,
    now_utc,
    set_csrf_cookie,
    set_refresh_cookie,
    validate_password_strength,
    verify_password,
)
from seed import ensure_seed_data


# Auth endpoints and user-library endpoints live together here while auth stays inside user-service.
PASSWORD_RESET_MESSAGE = "Если аккаунт существует, мы отправили письмо со ссылкой для сброса пароля"
logger = logging.getLogger(__name__)


def to_profile(user: User) -> ProfileResponse:
    return ProfileResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        displayName=user.display_name,
        handle=f"@{user.username}",
        joinedYear=user.joined_year,
    )


def build_token_response(user: User, access_token: str, access_expires_at) -> TokenResponse:
    expires_in = max(0, int((access_expires_at - now_utc()).total_seconds()))
    return TokenResponse(
        accessToken=access_token,
        expiresIn=expires_in,
        user=to_profile(user),
    )


def to_playlist(playlist: Playlist) -> PlaylistResponse:
    ordered_tracks = sorted(playlist.tracks, key=lambda item: item.position)
    return PlaylistResponse(
        id=playlist.id,
        userId=playlist.user_id,
        name=playlist.name,
        description=playlist.description,
        gradient=playlist.gradient,
        trackCount=len(ordered_tracks),
        trackIds=[item.track_id for item in ordered_tracks],
        isOwner=True,
    )


def get_owned_playlist_or_error(playlist_id: int, current_user: User, db: Session) -> Playlist:
    playlist = db.execute(select(Playlist).options(selectinload(Playlist.tracks)).where(Playlist.id == playlist_id)).scalar_one_or_none()
    if playlist is None:
        raise HTTPException(status_code=404, detail="Плейлист не найден")
    if playlist.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Можно редактировать только свои плейлисты")
    return playlist


def revoke_all_user_sessions(db: Session, user_id: int) -> None:
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now_utc())
    )


def set_auth_cookies(response: Response, refresh_token: str, expires_at) -> None:
    set_refresh_cookie(response, refresh_token, expires_at=expires_at)
    set_csrf_cookie(response, generate_csrf_token(), expires_at=expires_at)


def clear_auth_cookies(response: Response) -> None:
    clear_refresh_cookie(response)
    clear_csrf_cookie(response)


# Registration/login/dev-login all converge on the same session-issuing path.
def create_auth_session(db: Session, user: User, request: Request) -> tuple[str, TokenResponse, AuthSession]:
    refresh_expires_at = now_utc() + timedelta(days=settings.refresh_token_ttl_days)
    session_id = generate_token_id()
    token_jti = generate_token_id()
    refresh_token = create_refresh_token(user, session_id=session_id, token_jti=token_jti, expires_at=refresh_expires_at)
    auth_session = AuthSession(
        user_id=user.id,
        session_id=session_id,
        token_jti=token_jti,
        refresh_token_hash=hash_token(refresh_token),
        user_agent=request.headers.get("user-agent"),
        ip_address=get_client_ip(request),
        expires_at=refresh_expires_at,
        last_used_at=now_utc(),
    )
    db.add(auth_session)
    db.commit()

    access_token, access_expires_at = create_access_token(user, session_id=session_id)
    return refresh_token, build_token_response(user, access_token, access_expires_at), auth_session


def rotate_auth_session(db: Session, session: AuthSession, user: User, request: Request) -> tuple[str, TokenResponse]:
    refresh_expires_at = now_utc() + timedelta(days=settings.refresh_token_ttl_days)
    token_jti = generate_token_id()
    refresh_token = create_refresh_token(user, session_id=session.session_id, token_jti=token_jti, expires_at=refresh_expires_at)
    session.token_jti = token_jti
    session.refresh_token_hash = hash_token(refresh_token)
    session.expires_at = refresh_expires_at
    session.last_used_at = now_utc()
    session.user_agent = request.headers.get("user-agent")
    session.ip_address = get_client_ip(request)
    db.commit()

    access_token, access_expires_at = create_access_token(user, session_id=session.session_id)
    return refresh_token, build_token_response(user, access_token, access_expires_at)


def issue_auth_response(db: Session, user: User, request: Request, response: Response) -> TokenResponse:
    refresh_token, token_response, auth_session = create_auth_session(db, user, request)
    set_auth_cookies(response, refresh_token, expires_at=auth_session.expires_at)
    return token_response


def get_refresh_session_or_error(db: Session, request: Request) -> tuple[AuthSession, User, str]:
    refresh_token = get_refresh_token_from_request(request)
    payload = decode_token(refresh_token, expected_type="refresh")
    session = db.execute(select(AuthSession).where(AuthSession.session_id == payload["sid"])).scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Недействительный refresh-токен")
    if session.revoked_at is not None or session.expires_at <= now_utc():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Недействительный refresh-токен")
    if session.token_jti != payload["jti"] or session.refresh_token_hash != hash_token(refresh_token):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Недействительный refresh-токен")

    user = db.get(User, int(payload["sub"]))
    if user is None or session.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Недействительный refresh-токен")
    return session, user, refresh_token


def get_or_create_demo_user(db: Session) -> User:
    user = db.execute(select(User).where(User.email == settings.demo_email)).scalar_one_or_none()
    if user is not None:
        return user

    username = "demo"
    if db.execute(select(User).where(User.username == username)).scalar_one_or_none() is not None:
        username = f"demo-{generate_token_id()[:6]}"

    user = User(
        username=username,
        email=settings.demo_email,
        display_name="Demo User",
        password_hash=hash_password(settings.demo_password),
        joined_year=2026,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# Dev login is intentionally guarded by an env flag and must stay disabled for production.
def require_debug_auth_enabled() -> None:
    # TODO: Keep AUTH_DEBUG_ENABLED disabled in production before release.
    if not settings.auth_debug_enabled:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Не найдено")


def require_internal_service_token(x_internal_service_token: str | None = Header(default=None)) -> None:
    if not x_internal_service_token or not hmac.compare_digest(x_internal_service_token, settings.internal_service_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Internal service token is invalid")


def reset_music_signals(db: Session) -> InternalMusicSignalsResetResponse:
    deleted_playlist_tracks = db.query(PlaylistTrack).delete(synchronize_session=False)
    deleted_playlists = db.query(Playlist).delete(synchronize_session=False)
    deleted_likes = db.query(LikedTrack).delete(synchronize_session=False)
    deleted_history = db.query(HistoryItem).delete(synchronize_session=False)
    deleted_follows = db.query(FollowedArtist).delete(synchronize_session=False)
    deleted_interactions = db.query(Interaction).delete(synchronize_session=False)
    db.commit()
    return InternalMusicSignalsResetResponse(
        deletedLikes=deleted_likes,
        deletedHistoryItems=deleted_history,
        deletedFollowedArtists=deleted_follows,
        deletedPlaylists=deleted_playlists,
        deletedPlaylistTracks=deleted_playlist_tracks,
        deletedInteractions=deleted_interactions,
    )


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
    docs_url="/api/docs/users",
    openapi_url="/api/docs/users/openapi.json",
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


@app.post("/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    username = payload.username.strip()
    email = payload.email.strip().lower()
    existing_user = db.execute(
        select(User).where((func.lower(User.email) == email) | (User.username == username))
    ).scalar_one_or_none()
    if existing_user is not None:
        raise HTTPException(status_code=409, detail="Пользователь с таким email или именем пользователя уже существует")

    try:
        validate_password_strength(payload.password, email=email, username=username)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    user = User(
        username=username,
        email=email,
        display_name=payload.displayName,
        password_hash=hash_password(payload.password),
        joined_year=2026,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return issue_auth_response(db, user, request, response)


@app.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    client_ip = get_client_ip(request)
    login_value = payload.login.strip()
    normalized_login = login_value.lower()
    check_rate_limit("login-ip", client_ip)
    check_rate_limit("login-user", normalized_login)

    user = db.execute(
        select(User).where((func.lower(User.email) == normalized_login) | (User.username == login_value))
    ).scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Неверный логин или пароль")
    return issue_auth_response(db, user, request, response)


@app.post("/auth/refresh", response_model=TokenResponse)
def refresh_session(request: Request, response: Response, db: Session = Depends(get_db)):
    if request.cookies.get(settings.refresh_cookie_name):
        enforce_csrf(request)
    session, user, _ = get_refresh_session_or_error(db, request)
    refresh_token, token_response = rotate_auth_session(db, session, user, request)
    set_auth_cookies(response, refresh_token, expires_at=session.expires_at)
    return token_response


@app.post("/auth/logout", response_model=MessageResponse)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    if request.cookies.get(settings.refresh_cookie_name):
        enforce_csrf(request)
    try:
        session, _, _ = get_refresh_session_or_error(db, request)
    except HTTPException as exc:
        clear_auth_cookies(response)
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            return MessageResponse(message="Вы вышли из аккаунта")
        raise

    session.revoked_at = now_utc()
    db.commit()
    clear_auth_cookies(response)
    return MessageResponse(message="Вы вышли из аккаунта")


@app.post("/auth/logout-all", response_model=MessageResponse)
def logout_all(request: Request, response: Response, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    enforce_csrf(request)
    revoke_all_user_sessions(db, current_user.id)
    db.commit()
    clear_auth_cookies(response)
    return MessageResponse(message="Вы вышли на всех устройствах")


@app.post("/auth/password-reset/request", response_model=PasswordResetRequestResponse)
def request_password_reset(payload: PasswordResetRequest, request: Request, db: Session = Depends(get_db)):
    client_ip = get_client_ip(request)
    check_rate_limit("reset-ip", client_ip)
    check_rate_limit("reset-email", str(payload.email))

    user = db.execute(select(User).where(User.email == payload.email)).scalar_one_or_none()
    debug_reset_url = None
    if user is not None:
        db.execute(
            delete(PasswordResetToken).where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
        )
        raw_reset_token = generate_password_reset_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(raw_reset_token),
                expires_at=now_utc() + timedelta(minutes=settings.reset_token_ttl_minutes),
            )
        )
        db.commit()
        reset_url = build_reset_url(raw_reset_token)
        if not mailer.send_password_reset_email(
            to_email=user.email,
            display_name=user.display_name,
            reset_url=reset_url,
        ):
            logger.warning("Password reset email was not delivered for user_id=%s", user.id)
        if settings.auth_debug_enabled:
            # TODO: Remove debugResetUrl exposure before production release.
            debug_reset_url = reset_url

    return PasswordResetRequestResponse(message=PASSWORD_RESET_MESSAGE, debugResetUrl=debug_reset_url)


@app.post("/auth/password-reset/confirm", response_model=MessageResponse)
def confirm_password_reset(payload: PasswordResetConfirmRequest, db: Session = Depends(get_db)):
    try:
        password_reset_token = db.execute(
            select(PasswordResetToken)
            .where(
                PasswordResetToken.token_hash == hash_token(payload.token),
                PasswordResetToken.used_at.is_(None),
            )
        ).scalar_one_or_none()
        if password_reset_token is None or password_reset_token.expires_at <= now_utc():
            raise HTTPException(status_code=400, detail="Ссылка для сброса недействительна или уже истекла")

        user = db.get(User, password_reset_token.user_id)
        if user is None:
            raise HTTPException(status_code=400, detail="Ссылка для сброса недействительна или уже истекла")
        if verify_password(payload.password, user.password_hash):
            raise HTTPException(status_code=422, detail="Новый пароль не должен совпадать со старым")

        validate_password_strength(payload.password, email=user.email, username=user.username)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    user.password_hash = hash_password(payload.password)
    password_reset_token.used_at = now_utc()
    revoke_all_user_sessions(db, user.id)
    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.id != password_reset_token.id,
        )
        .values(used_at=now_utc())
    )
    db.commit()
    return MessageResponse(message="Пароль успешно изменён")


@app.post("/auth/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce_csrf(request)
    if not verify_password(payload.currentPassword, current_user.password_hash):
        raise HTTPException(status_code=401, detail="Текущий пароль введён неверно")
    if verify_password(payload.newPassword, current_user.password_hash):
        raise HTTPException(status_code=422, detail="Новый пароль не должен совпадать со старым")
    try:
        validate_password_strength(payload.newPassword, email=current_user.email, username=current_user.username)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    current_user.password_hash = hash_password(payload.newPassword)
    revoke_all_user_sessions(db, current_user.id)
    db.commit()
    clear_auth_cookies(response)
    return MessageResponse(message="Пароль успешно изменён")


@app.post("/auth/dev-login", response_model=TokenResponse)
def dev_login(request: Request, response: Response, db: Session = Depends(get_db)):
    require_debug_auth_enabled()
    user = get_or_create_demo_user(db)
    return issue_auth_response(db, user, request, response)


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
    return PlaylistResponse(
        id=playlist.id,
        userId=playlist.user_id,
        name=playlist.name,
        description=playlist.description,
        gradient=playlist.gradient,
        trackCount=0,
        trackIds=[],
        isOwner=True,
    )


@app.patch("/me/playlists/{playlist_id}", response_model=PlaylistResponse)
def update_playlist(
    playlist_id: int,
    payload: PlaylistUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    playlist = get_owned_playlist_or_error(playlist_id, current_user, db)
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
    playlist = get_owned_playlist_or_error(playlist_id, current_user, db)
    db.delete(playlist)
    db.commit()


@app.post("/me/playlists/{playlist_id}/tracks/{track_id}", response_model=PlaylistResponse)
def add_track_to_playlist(playlist_id: int, track_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    playlist = get_owned_playlist_or_error(playlist_id, current_user, db)
    existing = next((item for item in playlist.tracks if item.track_id == track_id), None)
    if existing is None:
        position = max((item.position for item in playlist.tracks), default=0) + 1
        db.add(PlaylistTrack(playlist_id=playlist.id, track_id=track_id, position=position))
        db.commit()
        playlist = get_owned_playlist_or_error(playlist_id, current_user, db)
    return to_playlist(playlist)


@app.delete("/me/playlists/{playlist_id}/tracks/{track_id}", response_model=PlaylistResponse)
def remove_track_from_playlist(playlist_id: int, track_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    playlist = get_owned_playlist_or_error(playlist_id, current_user, db)
    db.execute(delete(PlaylistTrack).where(PlaylistTrack.playlist_id == playlist_id, PlaylistTrack.track_id == track_id))
    db.commit()
    playlist = get_owned_playlist_or_error(playlist_id, current_user, db)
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


@app.get("/internal/users/{user_id}/signals", response_model=InternalUserSignalsResponse, dependencies=[Depends(require_internal_service_token)])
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


@app.post("/internal/demo/reset-music-signals", response_model=InternalMusicSignalsResetResponse, dependencies=[Depends(require_internal_service_token)])
def reset_internal_demo_music_signals(db: Session = Depends(get_db)):
    require_debug_auth_enabled()
    return reset_music_signals(db)


@app.post("/internal/auth/verify-access-token", response_model=InternalAccessTokenVerifyResponse, dependencies=[Depends(require_internal_service_token)])
def verify_internal_access_token(payload: InternalAccessTokenVerifyRequest, db: Session = Depends(get_db)):
    token_payload = decode_token(payload.accessToken, expected_type="access")
    try:
        user_id = int(token_payload["sub"])
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Недействительный токен") from exc

    session_id = token_payload.get("sid")
    if not session_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Недействительный токен")

    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Пользователь не найден")

    auth_session = db.execute(
        select(AuthSession).where(AuthSession.user_id == user_id, AuthSession.session_id == session_id)
    ).scalar_one_or_none()
    if auth_session is None or auth_session.revoked_at is not None or auth_session.expires_at <= now_utc():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Недействительный токен")

    return InternalAccessTokenVerifyResponse(userId=user_id)
