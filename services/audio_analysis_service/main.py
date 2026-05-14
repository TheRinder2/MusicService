from pathlib import Path
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from analyzer import extract_audio_features
from config import settings
from schemas import AnalyzeTrackRequest, AudioFeaturesResponse


app = FastAPI(
    title=settings.app_name,
    docs_url="/api/docs/audio-analysis",
    openapi_url="/api/docs/audio-analysis/openapi.json",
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


def resolve_audio_url(audio_url: str) -> str:
    if audio_url.startswith("http://") or audio_url.startswith("https://"):
        return audio_url
    return f"{settings.media_base_url.rstrip('/')}/{audio_url.lstrip('/')}"


def suffix_from_url(audio_url: str) -> str:
    suffix = Path(urlparse(audio_url).path).suffix
    return suffix or ".mp3"


@app.post("/analyze", response_model=AudioFeaturesResponse)
def analyze_track(payload: AnalyzeTrackRequest):
    resolved_url = resolve_audio_url(payload.audioUrl)
    try:
        response = httpx.get(resolved_url, timeout=30.0)
        response.raise_for_status()
        features = extract_audio_features(response.content, suffix=suffix_from_url(resolved_url))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Audio media could not be fetched") from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Audio analysis failed: {exc}") from exc

    return AudioFeaturesResponse(trackId=payload.trackId, **features)
