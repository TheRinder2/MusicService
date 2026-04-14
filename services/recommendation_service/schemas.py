from pydantic import BaseModel
from typing import List, Optional

class TrackRecommendation(BaseModel):
    id: int
    title: str
    artist: str
    genre: str
    similarity: float

class RecommendationResponse(BaseModel):
    user_id: int
    recommendations: List[TrackRecommendation]
