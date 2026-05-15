from fastapi.testclient import TestClient

import client
import main
from test_engine import sample_signals, sample_tracks


def test_wave_endpoint_requires_authentication():
    response = TestClient(main.app).get("/recommendations/1/wave?mode=calm")

    assert response.status_code == 401


def test_recommendations_endpoint_requires_authentication():
    response = TestClient(main.app).get("/recommendations/1")

    assert response.status_code == 401


def test_recommendations_endpoint_rejects_other_user_token(monkeypatch):
    async def fake_verify_access_token(_token):
        return 2

    monkeypatch.setattr(client, "verify_access_token", fake_verify_access_token)
    response = TestClient(main.app).get("/recommendations/1", headers={"Authorization": "Bearer token"})

    assert response.status_code == 403


def test_recommendations_endpoint_returns_personal_list(monkeypatch):
    async def fake_verify_access_token(_token):
        return 1

    async def fake_user_signals(_user_id):
        return sample_signals()

    async def fake_tracks():
        return sample_tracks()

    monkeypatch.setattr(client, "verify_access_token", fake_verify_access_token)
    monkeypatch.setattr(client, "get_user_signals", fake_user_signals)
    monkeypatch.setattr(client, "get_tracks", fake_tracks)

    response = TestClient(main.app).get("/recommendations/1", headers={"Authorization": "Bearer token"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["userId"] == 1
    assert payload["recommendations"]


def test_wave_endpoint_rejects_other_user_token(monkeypatch):
    async def fake_verify_access_token(_token):
        return 2

    monkeypatch.setattr(client, "verify_access_token", fake_verify_access_token)
    response = TestClient(main.app).get("/recommendations/1/wave?mode=calm", headers={"Authorization": "Bearer token"})

    assert response.status_code == 403


def test_wave_endpoint_returns_personal_queue(monkeypatch):
    async def fake_verify_access_token(_token):
        return 1

    async def fake_user_signals(_user_id):
        return sample_signals()

    async def fake_tracks():
        return sample_tracks()

    monkeypatch.setattr(client, "verify_access_token", fake_verify_access_token)
    monkeypatch.setattr(client, "get_user_signals", fake_user_signals)
    monkeypatch.setattr(client, "get_tracks", fake_tracks)

    response = TestClient(main.app).get("/recommendations/1/wave?mode=focus&limit=7", headers={"Authorization": "Bearer token"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["userId"] == 1
    assert payload["mode"] == "focus"
    assert len(payload["tracks"]) == 7
    assert payload["modelInfo"]["algorithm"] == "hybrid-sklearn-nearest-neighbors"
