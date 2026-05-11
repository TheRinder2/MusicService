from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class GenreResponse(BaseModel):
    id: int
    name: str
    gradient: int


class AdminGenreOption(GenreResponse):
    trackCount: int


class ArtistResponse(BaseModel):
    id: int
    name: str
    followers: str
    followersCount: int
    gradient: int
    bio: str | None = None
    coverUrl: str | None = None


class AlbumResponse(BaseModel):
    id: int
    title: str
    artist: str
    artistId: int
    year: int
    gradient: int
    coverUrl: str | None = None


class TrackAudioFeaturesResponse(BaseModel):
    tempoBpm: float
    rmsEnergy: float
    loudnessProxy: float
    spectralCentroid: float
    spectralBandwidth: float
    zeroCrossingRate: float
    onsetStrength: float
    rhythmDensity: float
    dynamicRange: float
    calmScore: float
    energeticScore: float
    focusScore: float
    analyzerVersion: str
    analyzedAt: datetime
    error: str | None = None


class AudioAnalysisOverviewResponse(BaseModel):
    trackCount: int
    analyzedCount: int
    missingCount: int
    failedCount: int


class TrackResponse(BaseModel):
    id: int
    title: str
    artist: str
    artistId: int
    album: str
    albumId: int
    duration: str
    durationSec: int
    gradient: int
    genre: str
    plays: str
    playsCount: int
    audioUrl: str
    coverUrl: str | None = None
    trackNumber: int
    audioFeatures: TrackAudioFeaturesResponse | None = None


class AdminTrackResponse(TrackResponse):
    year: int


class AdminAlbumUploadTrackManifest(BaseModel):
    clientFileName: str
    title: str
    trackNumber: int = Field(ge=1, le=999)

    @field_validator("clientFileName", "title")
    @classmethod
    def validate_text_fields(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Field cannot be empty")
        return normalized


class AdminAlbumUploadManifest(BaseModel):
    tracks: list[AdminAlbumUploadTrackManifest] = Field(min_length=1)


class AdminArtistOption(BaseModel):
    id: int
    name: str
    gradient: int
    followersCount: int
    albumCount: int
    trackCount: int
    bio: str | None = None
    coverUrl: str | None = None


class AdminAlbumOption(BaseModel):
    id: int
    title: str
    artistId: int
    artistName: str
    year: int
    gradient: int
    trackCount: int
    coverUrl: str | None = None


class AdminCatalogOptionsResponse(BaseModel):
    genres: list[AdminGenreOption]
    artists: list[AdminArtistOption]
    albums: list[AdminAlbumOption]


class AdminOverviewResponse(BaseModel):
    trackCount: int
    albumCount: int
    artistCount: int
    genreCount: int
    recentTracks: list[AdminTrackResponse]


class AdminTrackUpdateRequest(BaseModel):
    title: str
    artistName: str
    albumTitle: str
    genreName: str
    year: int = Field(ge=1900, le=2100)
    gradient: int = Field(ge=0, le=11)
    trackNumber: int = Field(ge=1, le=999)

    @field_validator("title", "artistName", "albumTitle", "genreName")
    @classmethod
    def validate_text_fields(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Field cannot be empty")
        return normalized


class AdminTrackListResponse(BaseModel):
    items: list[AdminTrackResponse]
    total: int
    limit: int
    offset: int


class AdminGenreUpdateRequest(BaseModel):
    name: str
    gradient: int = Field(ge=0, le=11)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Name cannot be empty")
        return normalized


class AdminArtistUpdateRequest(BaseModel):
    name: str
    gradient: int = Field(ge=0, le=11)
    followersCount: int = Field(ge=0, le=1_000_000_000)
    bio: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Name cannot be empty")
        return normalized

    @field_validator("bio")
    @classmethod
    def normalize_bio(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class AdminAlbumUpdateRequest(BaseModel):
    title: str
    artistId: int = Field(gt=0)
    year: int = Field(ge=1900, le=2100)
    gradient: int = Field(ge=0, le=11)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Title cannot be empty")
        return normalized


class ArtistApplicationCreateRequest(BaseModel):
    artistName: str

    @field_validator("artistName")
    @classmethod
    def validate_artist_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Artist name cannot be empty")
        return normalized


class ArtistApplicationResponse(BaseModel):
    id: int
    userId: int
    artistName: str
    status: str
    artistId: int | None = None
    artist: ArtistResponse | None = None
    adminNote: str | None = None
    createdAt: datetime
    reviewedAt: datetime | None = None


class ArtistProfileResponse(BaseModel):
    artist: ArtistResponse
    role: str


class AdminArtistApplicationReviewRequest(BaseModel):
    action: str
    adminNote: str | None = None
    artistId: int | None = Field(default=None, gt=0)

    @field_validator("action")
    @classmethod
    def validate_action(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"approve", "reject"}:
            raise ValueError("Action must be approve or reject")
        return normalized

    @field_validator("adminNote")
    @classmethod
    def normalize_admin_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class HomeResponse(BaseModel):
    topTracks: list[TrackResponse]
    featuredAlbums: list[AlbumResponse]
    genres: list[GenreResponse]
    trendingArtists: list[ArtistResponse]


class SearchResponse(BaseModel):
    tracks: list[TrackResponse]
    albums: list[AlbumResponse]
    artists: list[ArtistResponse]
