from fastapi import FastAPI, HTTPException
import client
import engine
import schemas
import os

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Recommendation Service")

# CORS конфигурация - до production внутренние сервисы должны общаться только внутри сети
allowed_origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/recommendations/{user_id}", response_model=schemas.RecommendationResponse)
async def get_recommendations(user_id: int):
    try:
        # 1. Get user interactions
        interactions = await client.get_user_interactions(user_id)
        
        # 2. Get all tracks
        tracks = await client.get_all_tracks()
        
        # 3. Generate recommendations
        recos = engine.generate_recommendations(interactions, tracks)
        
        return {
            "user_id": user_id,
            "recommendations": recos
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
def health_check():
    return {"status": "healthy"}
