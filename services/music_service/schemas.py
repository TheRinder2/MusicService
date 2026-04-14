from pydantic import BaseModel
from typing import Optional

class TrackBase(BaseModel):
    title: str
    artist: str
    genre: str
    danceability: float
    energy: float
    tempo: float
    valence: float
    acousticness: float

class TrackCreate(TrackBase):
    pass

class Track(TrackBase):
    id: int

    class Config:
        from_attributes = True
        orm_mode = True
