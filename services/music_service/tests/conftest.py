import os
from pathlib import Path
import sys
import tempfile

import jwt
from fastapi import HTTPException, status


MUSIC_SERVICE_DIR = Path(__file__).resolve().parents[1]
if str(MUSIC_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(MUSIC_SERVICE_DIR))

TEST_DB_PATH = Path(tempfile.gettempdir()) / "beatquest_music_service_test.sqlite3"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["ADMIN_TOKEN"] = "test-admin-token"
os.environ["PUBLIC_MEDIA_BASE_URL"] = "/media"
os.environ["JWT_SECRET"] = "test-music-service-jwt-secret-at-least-32-bytes"

import pytest
from fastapi.testclient import TestClient

import main as music_main
from database import Base, engine


music_main.ensure_seed_data = lambda db: None


@pytest.fixture()
def uploaded_assets(monkeypatch):
    stored_assets = {}

    def fake_upload_binary(key: str, content: bytes, content_type: str | None = None) -> str:
        stored_assets[key] = {"content": content, "content_type": content_type}
        return key

    monkeypatch.setattr(music_main, "upload_binary", fake_upload_binary)
    return stored_assets


@pytest.fixture()
def client(uploaded_assets, monkeypatch):
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    def fake_verify_access_token(access_token: str) -> int:
        payload = jwt.decode(access_token, "test-music-service-jwt-secret-at-least-32-bytes", algorithms=["HS256"])
        if payload.get("sid") == "revoked-session":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
        return int(payload["sub"])

    monkeypatch.setattr(music_main, "verify_access_token_with_user_service", fake_verify_access_token)

    with TestClient(music_main.app) as test_client:
        yield test_client
