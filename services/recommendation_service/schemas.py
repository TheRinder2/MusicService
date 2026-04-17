from pydantic import BaseModel


class TrackRecommendation(BaseModel):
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
    score: float
    reasons: list[str]


class RecommendationResponse(BaseModel):
    userId: int
    recommendations: list[TrackRecommendation]
