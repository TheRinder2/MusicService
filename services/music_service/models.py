from sqlalchemy import Column, Integer, String, Float
from database import Base

class Track(Base):
    __tablename__ = "tracks"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    artist = Column(String, index=True)
    genre = Column(String)
    
    # Recommendation features
    danceability = Column(Float)
    energy = Column(Float)
    tempo = Column(Float)
    valence = Column(Float)
    acousticness = Column(Float)
