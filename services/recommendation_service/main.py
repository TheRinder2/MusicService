import httpx
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

import client
import engine
from config import settings
from schemas import RecommendationResponse, WaveResponse


app = FastAPI(
    title=settings.app_name,
    docs_url="/api/docs/recommendations",
    openapi_url="/api/docs/recommendations/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
bearer_scheme = HTTPBearer(auto_error=False)


@app.get("/health")
def health_check():
    return {"status": "healthy"}


async def require_current_user(user_id: int, credentials: HTTPAuthorizationCredentials | None) -> None:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    verified_user_id = await client.verify_access_token(credentials.credentials)
    if verified_user_id != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Recommendations are available only for the current user")


@app.get("/recommendations/{user_id}", response_model=RecommendationResponse)
async def get_recommendations(user_id: int, credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)):
    try:
        await require_current_user(user_id, credentials)
        user_signals = await client.get_user_signals(user_id)
        tracks = await client.get_tracks()
        recommendations = engine.generate_recommendations(user_signals, tracks)
        return RecommendationResponse(userId=user_id, recommendations=recommendations)
    except HTTPException:
        raise
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in {401, 403}:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required") from exc
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/recommendations/{user_id}/wave", response_model=WaveResponse)
async def get_wave_recommendations(
    user_id: int,
    mode: str = Query(default=engine.DEFAULT_WAVE_MODE, pattern="^(calm|energetic|focus|discovery|familiar)$"),
    limit: int = Query(default=30, ge=1, le=60),
    seed: int | None = Query(default=None),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
):
    try:
        await require_current_user(user_id, credentials)
        user_signals = await client.get_user_signals(user_id)
        tracks = await client.get_tracks()
        wave = engine.generate_wave(user_signals, tracks, mode=mode, limit=limit, seed=seed)
        return WaveResponse(userId=user_id, **wave)
    except HTTPException:
        raise
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in {401, 403}:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required") from exc
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
