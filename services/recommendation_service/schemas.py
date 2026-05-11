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


class WaveModelInfo(BaseModel):
    algorithm: str
    strategy: str | None = None
    modeLabel: str
    modeDescription: str
    signalsUsed: list[str]
    signalCount: int
    catalogSize: int
    clusterCount: int
    seed: int | None = None


class WaveResponse(BaseModel):
    userId: int
    mode: str
    tracks: list[TrackRecommendation]
    modelInfo: WaveModelInfo
