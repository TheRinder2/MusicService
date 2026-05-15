from datetime import datetime, timedelta
import io
import wave

import jwt
import pytest
from sqlalchemy.exc import IntegrityError

from database import SessionLocal
from models import Artist, ArtistApplication


TEST_JWT_SECRET = "test-music-service-jwt-secret-at-least-32-bytes"


def auth_headers(user_id: int | str = 42, session_id: str = "test-session"):
    token = jwt.encode(
        {
            "sub": str(user_id),
            "type": "access",
            "sid": session_id,
            "iat": datetime.utcnow(),
            "exp": datetime.utcnow() + timedelta(minutes=15),
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


def make_wav_bytes(duration_seconds: int = 1) -> bytes:
    frame_rate = 8000
    sample_count = duration_seconds * frame_rate
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(frame_rate)
        wav_file.writeframes(b"\x00\x00" * sample_count)
    return buffer.getvalue()


def create_application(client, user_id: int = 42, artist_name: str = "Portal Artist"):
    return client.post(
        "/me/artist-application",
        headers=auth_headers(user_id),
        json={"artistName": artist_name},
    )


def approve_application(client, application_id: int):
    return client.patch(
        f"/admin/artist-applications/{application_id}",
        headers={"X-Admin-Token": "test-admin-token"},
        json={"action": "approve"},
    )


def create_existing_artist(name: str = "Existing Artist"):
    with SessionLocal() as db:
        artist = Artist(name=name, gradient=0)
        db.add(artist)
        db.commit()
        db.refresh(artist)
        return artist.id


def test_artist_application_requires_auth(client):
    response = client.post("/me/artist-application", json={"artistName": "No Token Artist"})

    assert response.status_code == 401


def test_artist_application_rejects_invalid_token_subject(client):
    response = client.post(
        "/me/artist-application",
        headers=auth_headers(user_id="not-a-number"),
        json={"artistName": "Bad Token Artist"},
    )

    assert response.status_code == 401


def test_artist_application_rejects_revoked_session(client):
    response = client.post(
        "/me/artist-application",
        headers=auth_headers(session_id="revoked-session"),
        json={"artistName": "Revoked Session Artist"},
    )

    assert response.status_code == 401


def test_authenticated_user_creates_artist_application(client):
    response = create_application(client)

    assert response.status_code == 201
    payload = response.json()
    assert payload["userId"] == 42
    assert payload["artistName"] == "Portal Artist"
    assert payload["status"] == "pending"
    assert payload["artistId"] is None


def test_artist_application_rejects_duplicate_active_application(client):
    first = create_application(client)
    assert first.status_code == 201

    second = create_application(client, artist_name="Another Artist")

    assert second.status_code == 409
    assert second.json()["detail"] == "Artist application already exists"


def test_artist_application_active_status_is_unique_in_database(client):
    with SessionLocal() as db:
        db.add(ArtistApplication(user_id=77, artist_name="First Active", status="pending"))
        db.add(ArtistApplication(user_id=77, artist_name="Second Active", status="approved"))

        with pytest.raises(IntegrityError):
            db.commit()


def test_artist_application_rejects_existing_artist_name(client):
    create_existing_artist("Taken Artist")

    response = create_application(client, artist_name="taken artist")

    assert response.status_code == 409
    assert response.json()["detail"] == "Artist with this name already exists"


def test_admin_approve_creates_artist_membership(client):
    application = create_application(client)
    application_id = application.json()["id"]

    approved = approve_application(client, application_id)

    assert approved.status_code == 200
    payload = approved.json()
    assert payload["status"] == "approved"
    assert payload["artist"]["name"] == "Portal Artist"

    profile = client.get("/me/artist-profile", headers=auth_headers())
    assert profile.status_code == 200
    assert profile.json()["artist"]["id"] == payload["artistId"]
    assert profile.json()["role"] == "owner"


def test_admin_approve_rejects_name_that_became_existing(client):
    application = create_application(client, artist_name="Late Collision")
    create_existing_artist("late collision")

    approved = approve_application(client, application.json()["id"])

    assert approved.status_code == 409
    assert approved.json()["detail"] == "Artist with this name already exists"


def test_admin_approve_rejects_explicit_existing_artist_link(client):
    application = create_application(client, artist_name="New Artist")
    artist_id = create_existing_artist("Existing Link Target")

    approved = client.patch(
        f"/admin/artist-applications/{application.json()['id']}",
        headers={"X-Admin-Token": "test-admin-token"},
        json={"action": "approve", "artistId": artist_id},
    )

    assert approved.status_code == 400
    assert approved.json()["detail"] == "Linking existing artists is not supported for artist applications"


def test_admin_cannot_delete_owned_artist_without_catalog_items(client):
    application = create_application(client, artist_name="Owned Empty Artist")
    approved = approve_application(client, application.json()["id"])
    artist_id = approved.json()["artistId"]

    response = client.delete(
        f"/admin/artists/{artist_id}",
        headers={"X-Admin-Token": "test-admin-token"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Artist still has artist portal ownership records"


def test_user_without_membership_cannot_upload_artist_track(client):
    response = client.post(
        "/me/artist/upload-track",
        headers=auth_headers(user_id=99),
        data={
            "title": "Unauthorized Song",
            "album_title": "Unauthorized Album",
            "genre_name": "Electronic",
            "year": "2026",
            "gradient": "4",
            "track_number": "1",
        },
        files={"audio_file": ("unauthorized.wav", make_wav_bytes(), "audio/wav")},
    )

    assert response.status_code == 403


def test_approved_artist_uploads_track_to_catalog(client, uploaded_assets):
    application = create_application(client)
    approve_application(client, application.json()["id"])

    response = client.post(
        "/me/artist/upload-track",
        headers=auth_headers(),
        data={
            "title": "Portal Song",
            "album_title": "Portal Album",
            "genre_name": "Electronic",
            "year": "2026",
            "gradient": "4",
            "track_number": "1",
        },
        files={
            "audio_file": ("portal-song.wav", make_wav_bytes(), "audio/wav"),
            "cover_file": ("portal-cover.png", b"cover", "image/png"),
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["title"] == "Portal Song"
    assert payload["artist"] == "Portal Artist"
    assert payload["audioUrl"].startswith("/media/audio/uploads/portal-artist-portal-album-portal-song-")
    assert ".wav?v=" in payload["audioUrl"]
    assert "audio/uploads/portal-artist-portal-album-portal-song.wav" not in uploaded_assets
    assert any(
        key.startswith("audio/uploads/portal-artist-portal-album-portal-song-") and key.endswith(".wav")
        for key in uploaded_assets
    )


def test_artist_upload_rejects_unsupported_audio_type(client):
    application = create_application(client, artist_name="Invalid Audio Artist")
    approve_application(client, application.json()["id"])

    response = client.post(
        "/me/artist/upload-track",
        headers=auth_headers(),
        data={
            "title": "Bad Audio",
            "album_title": "Bad Album",
            "genre_name": "Electronic",
            "year": "2026",
            "gradient": "4",
            "track_number": "1",
        },
        files={"audio_file": ("bad-audio.txt", b"not audio", "text/plain")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Unsupported audio file type"


def test_artist_upload_rejects_unsupported_cover_type(client):
    application = create_application(client, artist_name="Invalid Cover Artist")
    approve_application(client, application.json()["id"])

    response = client.post(
        "/me/artist/upload-track",
        headers=auth_headers(),
        data={
            "title": "Bad Cover",
            "album_title": "Bad Album",
            "genre_name": "Electronic",
            "year": "2026",
            "gradient": "4",
            "track_number": "1",
        },
        files={
            "audio_file": ("bad-cover.wav", make_wav_bytes(), "audio/wav"),
            "cover_file": ("bad-cover.txt", b"not image", "text/plain"),
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Unsupported image file type"
