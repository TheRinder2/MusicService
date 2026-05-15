from datetime import datetime

from pydantic import AliasChoices, BaseModel, Field


# API payloads stay in one place so backend and frontend contracts evolve together.
class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str
    displayName: str


class LoginRequest(BaseModel):
    login: str = Field(validation_alias=AliasChoices("login", "email"), min_length=1)
    password: str


class ProfileResponse(BaseModel):
    id: int
    username: str
    email: str
    displayName: str
    handle: str
    joinedYear: int


class TokenResponse(BaseModel):
    accessToken: str
    tokenType: str = "bearer"
    expiresIn: int
    user: ProfileResponse


class InternalAccessTokenVerifyRequest(BaseModel):
    accessToken: str = Field(min_length=1)


class InternalAccessTokenVerifyResponse(BaseModel):
    userId: int


class MessageResponse(BaseModel):
    message: str


class PasswordResetRequest(BaseModel):
    email: str


class PasswordResetRequestResponse(BaseModel):
    message: str
    debugResetUrl: str | None = None


class PasswordResetConfirmRequest(BaseModel):
    token: str = Field(min_length=1)
    password: str


class ChangePasswordRequest(BaseModel):
    currentPassword: str = Field(min_length=1)
    newPassword: str = Field(min_length=1)


class IdListResponse(BaseModel):
    ids: list[int]


class HistoryEntryResponse(BaseModel):
    id: int
    trackId: int
    playedAt: datetime


class PlaylistTrackRef(BaseModel):
    id: int
    trackId: int
    position: int


class PlaylistResponse(BaseModel):
    id: int
    userId: int
    name: str
    description: str | None = None
    gradient: int
    trackCount: int
    trackIds: list[int]
    isOwner: bool


class PlaylistCreateRequest(BaseModel):
    name: str
    description: str | None = None
    gradient: int = 0


class PlaylistUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    gradient: int | None = None


class InteractionCreateRequest(BaseModel):
    trackId: int
    interactionType: str
    weight: int = 1


class InteractionResponse(BaseModel):
    id: int
    trackId: int
    interactionType: str
    weight: int
    createdAt: datetime


class HistoryCreateRequest(BaseModel):
    trackId: int


class InternalUserSignalsResponse(BaseModel):
    userId: int
    likedTrackIds: list[int]
    historyTrackIds: list[int]
    followedArtistIds: list[int]
    playlistTrackIds: list[int]


class InternalMusicSignalsResetResponse(BaseModel):
    deletedLikes: int
    deletedHistoryItems: int
    deletedFollowedArtists: int
    deletedPlaylists: int
    deletedPlaylistTracks: int
    deletedInteractions: int
