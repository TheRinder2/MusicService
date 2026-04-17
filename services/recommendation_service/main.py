from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

import client
import engine
from config import settings
from schemas import RecommendationResponse


app = FastAPI(
    title=settings.app_name,
    docs_url="/api/docs/recommendations",
    openapi_url="/api/docs/recommendations/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/recommendations/{user_id}", response_model=RecommendationResponse)
async def get_recommendations(user_id: int):
    try:
        user_signals = await client.get_user_signals(user_id)
        tracks = await client.get_tracks()
        recommendations = engine.generate_recommendations(user_signals, tracks)
        return RecommendationResponse(userId=user_id, recommendations=recommendations)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
