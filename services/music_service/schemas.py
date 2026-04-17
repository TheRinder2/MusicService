from pydantic import BaseModel


class GenreResponse(BaseModel):
    id: int
    name: str
    gradient: int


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


class HomeResponse(BaseModel):
    topTracks: list[TrackResponse]
    featuredAlbums: list[AlbumResponse]
    genres: list[GenreResponse]
    trendingArtists: list[ArtistResponse]


class SearchResponse(BaseModel):
    tracks: list[TrackResponse]
    albums: list[AlbumResponse]
    artists: list[ArtistResponse]
