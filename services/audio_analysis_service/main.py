import ipaddress
from pathlib import Path
import socket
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
    allow_origins=settings.allowed_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    return {"status": "healthy"}


def resolve_audio_url(audio_url: str) -> str:
    parsed_url = urlparse(audio_url)
    if parsed_url.scheme in {"http", "https"}:
        validate_media_url(audio_url)
        return audio_url
    if parsed_url.scheme:
        raise ValueError("Audio URL scheme is not allowed")
    return f"{settings.media_base_url.rstrip('/')}/{audio_url.lstrip('/')}"


def suffix_from_url(audio_url: str) -> str:
    suffix = Path(urlparse(audio_url).path).suffix
    return suffix or ".mp3"


def validate_media_url(audio_url: str) -> None:
    parsed_url = urlparse(audio_url)
    if parsed_url.scheme not in {"http", "https"}:
        raise ValueError("Audio URL scheme is not allowed")
    host = (parsed_url.hostname or "").lower()
    if not host:
        raise ValueError("Audio URL host is required")
    if host not in settings.media_allowed_host_set:
        raise ValueError("Audio URL host is not allowed")
    if is_private_or_local_host(host):
        raise ValueError("Audio URL host is not allowed")


def is_private_or_local_host(host: str) -> bool:
    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            addresses = [ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(host, None)]
        except socket.gaierror:
            return False

    return any(
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
        or address.is_multicast
        or address.is_unspecified
        for address in addresses
    )


def validate_media_response(response: httpx.Response, resolved_url: str) -> None:
    content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    suffix = suffix_from_url(resolved_url).lower()
    if content_type and not (
        content_type.startswith("audio/")
        or content_type in {"application/octet-stream", "binary/octet-stream"}
    ):
        raise ValueError("Audio media content type is not allowed")
    if suffix not in {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac"}:
        raise ValueError("Audio media extension is not allowed")


def read_limited_response(response: httpx.Response) -> bytes:
    chunks = []
    total_size = 0
    for chunk in response.iter_bytes():
        total_size += len(chunk)
        if total_size > settings.max_audio_bytes:
            raise ValueError("Audio media is too large")
        chunks.append(chunk)
    return b"".join(chunks)


@app.post("/analyze", response_model=AudioFeaturesResponse)
def analyze_track(payload: AnalyzeTrackRequest):
    try:
        resolved_url = resolve_audio_url(payload.audioUrl)
        with httpx.stream("GET", resolved_url, timeout=30.0, follow_redirects=False) as response:
            response.raise_for_status()
            validate_media_response(response, resolved_url)
            audio_bytes = read_limited_response(response)
        features = extract_audio_features(audio_bytes, suffix=suffix_from_url(resolved_url))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Audio media could not be fetched") from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"Audio analysis failed: {exc}") from exc

    return AudioFeaturesResponse(trackId=payload.trackId, **features)
