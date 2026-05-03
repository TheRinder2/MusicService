import os
from pathlib import Path
import sys
import tempfile


MUSIC_SERVICE_DIR = Path(__file__).resolve().parents[1]
if str(MUSIC_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(MUSIC_SERVICE_DIR))

TEST_DB_PATH = Path(tempfile.gettempdir()) / "beatquest_music_service_test.sqlite3"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["ADMIN_TOKEN"] = "test-admin-token"
os.environ["PUBLIC_MEDIA_BASE_URL"] = "/media"
os.environ["JWT_SECRET"] = "test-jwt-secret"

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
def client(uploaded_assets):
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    with TestClient(music_main.app) as test_client:
        yield test_client
