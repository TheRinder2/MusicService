from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
import models
import schemas
import database
import os

# Create tables on startup
models.Base.metadata.create_all(bind=database.engine)

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="User Service")

# CORS конфигурация - до production внутренние сервисы должны общаться только внутри сети
allowed_origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/users/", response_model=schemas.User)
def create_user(user: schemas.UserCreate, db: Session = Depends(database.get_db)):
    db_user = models.User(username=user.username, email=user.email)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

@app.get("/users/{user_id}", response_model=schemas.User)
def read_user(user_id: int, db: Session = Depends(database.get_db)):
    db_user = db.query(models.User).filter(models.User.id == user_id).first()
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return db_user

@app.post("/users/{user_id}/interactions/", response_model=schemas.Interaction)
def create_interaction(user_id: int, interaction: schemas.InteractionCreate, db: Session = Depends(database.get_db)):
    db_interaction = models.Interaction(**interaction.model_dump(), user_id=user_id)
    db.add(db_interaction)
    db.commit()
    db.refresh(db_interaction)
    return db_interaction

@app.get("/users/{user_id}/interactions/", response_model=List[schemas.Interaction])
def read_interactions(user_id: int, db: Session = Depends(database.get_db)):
    return db.query(models.Interaction).filter(models.Interaction.user_id == user_id).all()

@app.get("/health")
def health_check():
    return {"status": "healthy"}
