from pydantic import BaseModel, Field


class AnalyzeTrackRequest(BaseModel):
    trackId: int
    title: str
    artist: str
    genre: str
    audioUrl: str = Field(min_length=1)


class AudioFeaturesResponse(BaseModel):
    trackId: int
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
