from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
import models
import schemas
import database
import os

# Create tables on startup (simple approach for now, Alembic can be added later)
models.Base.metadata.create_all(bind=database.engine)

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Music Service")

# CORS конфигурация - до production внутренние сервисы должны общаться только внутри сети
allowed_origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/tracks/", response_model=schemas.Track)
def create_track(track: schemas.TrackCreate, db: Session = Depends(database.get_db)):
    db_track = models.Track(**track.model_dump())
    db.add(db_track)
    db.commit()
    db.refresh(db_track)
    return db_track

@app.get("/tracks/", response_model=List[schemas.Track])
def read_tracks(skip: int = 0, limit: int = 100, db: Session = Depends(database.get_db)):
    return db.query(models.Track).offset(skip).limit(limit).all()

@app.get("/tracks/{track_id}", response_model=schemas.Track)
def read_track(track_id: int, db: Session = Depends(database.get_db)):
    db_track = db.query(models.Track).filter(models.Track.id == track_id).first()
    if db_track is None:
        raise HTTPException(status_code=404, detail="Track not found")
    return db_track

@app.get("/health")
def health_check():
    return {"status": "healthy"}
