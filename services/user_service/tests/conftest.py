import os
from pathlib import Path
import sys
import tempfile


USER_SERVICE_DIR = Path(__file__).resolve().parents[1]
if str(USER_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(USER_SERVICE_DIR))

TEST_DB_PATH = Path(tempfile.gettempdir()) / "beatquest_user_service_test.sqlite3"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["AUTH_DEBUG_ENABLED"] = "true"
os.environ["MAIL_ENABLED"] = "false"
os.environ["INTERNAL_SERVICE_TOKEN"] = "test-internal-token"
os.environ["JWT_SECRET"] = "test-user-service-jwt-secret-at-least-32-bytes"
os.environ["COOKIE_SECURE"] = "false"
os.environ["COOKIE_PATH"] = "/api/users"
os.environ["CSRF_COOKIE_PATH"] = "/"
os.environ["COOKIE_SAME_SITE"] = "lax"
os.environ["APP_BASE_URL"] = "http://localhost"

import pytest
from fastapi.testclient import TestClient

from database import Base, SessionLocal, engine
from main import app
from seed import ensure_seed_data
from security import reset_rate_limits


@pytest.fixture()
def client():
    reset_rate_limits()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_seed_data(db)
    finally:
        db.close()

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def db_session():
    reset_rate_limits()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    seeded_db = SessionLocal()
    try:
        ensure_seed_data(seeded_db)
    finally:
        seeded_db.close()

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
