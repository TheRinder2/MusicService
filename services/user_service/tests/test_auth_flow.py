from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from models import AuthSession, FollowedArtist, HistoryItem, Interaction, LikedTrack, PasswordResetToken, Playlist, PlaylistTrack, User
from cleanup import cleanup_expired_auth_artifacts
from mailer import mailer
from security import hash_password, now_utc
from config import settings


def csrf_headers(client):
    csrf_token = get_test_cookie(client, "beatquest_csrf_token")
    return {"X-CSRF-Token": csrf_token} if csrf_token else {}


def get_test_cookie(client, name):
    fallback_value = None
    for cookie in client.cookies.jar:
        if cookie.name != name:
            continue
        if cookie.path == "/":
            return cookie.value
        fallback_value = cookie.value
    return fallback_value


def get_test_cookie_paths(client, name):
    return sorted({cookie.path for cookie in client.cookies.jar if cookie.name == name})


def mirror_auth_cookies(client):
    return None


def internal_headers():
    return {"X-Internal-Service-Token": settings.internal_service_token}


def register_user(client, *, email="alice@example.com", username="alice", password="StrongPass123"):
    response = client.post(
        "/auth/register",
        json={
            "username": username,
            "email": email,
            "password": password,
            "displayName": "Alice",
        },
    )
    assert response.status_code == 201
    mirror_auth_cookies(client)
    return response


def login_user(client, *, email="alice@example.com", password="StrongPass123"):
    response = client.post("/auth/login", json={"login": email, "password": password})
    assert response.status_code == 200
    mirror_auth_cookies(client)
    return response


def extract_token(debug_reset_url):
    query = parse_qs(urlparse(debug_reset_url).query)
    return query["token"][0]


def test_register_returns_access_token_and_refresh_cookie(client):
    response = register_user(client)
    payload = response.json()

    assert payload["accessToken"]
    assert payload["tokenType"] == "bearer"
    assert payload["user"]["email"] == "alice@example.com"
    assert get_test_cookie(client, "beatquest_refresh_token")
    assert get_test_cookie(client, "beatquest_csrf_token")
    assert get_test_cookie_paths(client, "beatquest_refresh_token") == ["/api/users"]
    assert get_test_cookie_paths(client, "beatquest_csrf_token") == ["/"]


def test_internal_access_token_verifier_accepts_active_session(client):
    response = register_user(client)

    verified = client.post(
        "/internal/auth/verify-access-token",
        headers=internal_headers(),
        json={"accessToken": response.json()["accessToken"]},
    )

    assert verified.status_code == 200
    assert verified.json()["userId"] == response.json()["user"]["id"]


def test_internal_access_token_verifier_requires_service_token(client):
    response = register_user(client)

    verified = client.post(
        "/internal/auth/verify-access-token",
        json={"accessToken": response.json()["accessToken"]},
    )

    assert verified.status_code == 403


def test_internal_access_token_verifier_rejects_revoked_session(client):
    response = register_user(client)
    access_token = response.json()["accessToken"]
    logout = client.post(
        "/auth/logout-all",
        headers={**csrf_headers(client), "Authorization": f"Bearer {access_token}"},
    )
    assert logout.status_code == 200

    verified = client.post(
        "/internal/auth/verify-access-token",
        headers=internal_headers(),
        json={"accessToken": access_token},
    )

    assert verified.status_code == 401


def test_login_rejects_invalid_credentials_without_revealing_email(client):
    register_user(client)

    wrong_password = client.post("/auth/login", json={"login": "alice@example.com", "password": "wrong-password"})
    unknown_email = client.post("/auth/login", json={"login": "nobody@example.com", "password": "wrong-password"})

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json()["detail"] == "Неверный логин или пароль"
    assert unknown_email.json()["detail"] == "Неверный логин или пароль"


def test_login_accepts_email_or_username(client):
    register_user(client, email="alice@example.com", username="alice")

    email_login = client.post("/auth/login", json={"login": "ALICE@example.com", "password": "StrongPass123"})
    username_login = client.post("/auth/login", json={"login": "alice", "password": "StrongPass123"})
    legacy_email_login = client.post("/auth/login", json={"email": "alice@example.com", "password": "StrongPass123"})

    assert email_login.status_code == 200
    assert username_login.status_code == 200
    assert legacy_email_login.status_code == 200


def test_usernames_are_case_sensitive(client):
    register_user(client, email="alice@example.com", username="alice")

    response = register_user(client, email="second@example.com", username="Alice")
    wrong_case_login = client.post("/auth/login", json={"login": "ALICE", "password": "StrongPass123"})
    exact_case_login = client.post("/auth/login", json={"login": "Alice", "password": "StrongPass123"})

    assert response.json()["user"]["username"] == "Alice"
    assert wrong_case_login.status_code == 401
    assert exact_case_login.status_code == 200


def test_register_rejects_exact_duplicate_username(client):
    register_user(client, email="alice@example.com", username="alice")

    response = client.post(
        "/auth/register",
        json={
            "username": "alice",
            "email": "second@example.com",
            "password": "StrongPass123",
            "displayName": "Second Alice",
        },
    )

    assert response.status_code == 409


def test_refresh_rotates_session_and_rejects_stale_refresh_token(client):
    register_user(client)

    old_refresh = get_test_cookie(client, "beatquest_refresh_token")
    old_csrf = get_test_cookie(client, "beatquest_csrf_token")
    refreshed = client.post(
        "/auth/refresh",
        headers=csrf_headers(client),
        cookies={
            "beatquest_refresh_token": old_refresh,
            "beatquest_csrf_token": old_csrf,
        },
    )
    assert refreshed.status_code == 200
    mirror_auth_cookies(client)

    new_refresh = get_test_cookie(client, "beatquest_refresh_token")
    assert new_refresh
    assert new_refresh != old_refresh

    client.cookies.set("beatquest_refresh_token", old_refresh)
    client.cookies.set("beatquest_csrf_token", old_csrf)
    stale_refresh = client.post("/auth/refresh", headers={"X-CSRF-Token": old_csrf})

    assert stale_refresh.status_code in (401, 403)


def test_logout_clears_auth_cookies(client):
    register_user(client)

    response = client.post("/auth/logout", headers=csrf_headers(client))

    assert response.status_code == 200
    assert response.json()["message"] == "Вы вышли из аккаунта"
    assert not get_test_cookie(client, "beatquest_refresh_token")
    assert not get_test_cookie(client, "beatquest_csrf_token")


def test_password_reset_request_sends_email_and_confirm_revokes_sessions(client, monkeypatch):
    register_user(client)
    sent_emails = []

    def fake_send_password_reset_email(**kwargs):
        sent_emails.append(kwargs)
        return True

    monkeypatch.setattr(mailer, "send_password_reset_email", fake_send_password_reset_email)
    response = client.post("/auth/password-reset/request", json={"email": "alice@example.com"})

    assert response.status_code == 200
    assert response.json()["debugResetUrl"]
    assert sent_emails[0]["to_email"] == "alice@example.com"

    reset_token = extract_token(response.json()["debugResetUrl"])
    old_refresh = get_test_cookie(client, "beatquest_refresh_token")
    old_csrf = get_test_cookie(client, "beatquest_csrf_token")

    confirm = client.post("/auth/password-reset/confirm", json={"token": reset_token, "password": "NewStrongPass123"})
    assert confirm.status_code == 200

    old_login = client.post("/auth/login", json={"email": "alice@example.com", "password": "StrongPass123"})
    new_login = client.post("/auth/login", json={"email": "alice@example.com", "password": "NewStrongPass123"})
    mirror_auth_cookies(client)

    assert old_login.status_code == 401
    assert new_login.status_code == 200

    client.cookies.set("beatquest_refresh_token", old_refresh)
    client.cookies.set("beatquest_csrf_token", old_csrf)
    revoked_refresh = client.post("/auth/refresh", headers={"X-CSRF-Token": old_csrf})
    assert revoked_refresh.status_code in (401, 403)


def test_password_reset_request_stays_neutral_when_mail_delivery_fails(client, monkeypatch):
    register_user(client)
    monkeypatch.setattr(mailer, "send_password_reset_email", lambda **_: False)

    response = client.post("/auth/password-reset/request", json={"email": "alice@example.com"})

    assert response.status_code == 200
    assert response.json()["message"].startswith("Если аккаунт существует")
    assert response.json()["debugResetUrl"]


def test_dev_login_is_disabled_when_debug_flag_off(client, monkeypatch):
    from config import settings

    monkeypatch.setattr(settings, "auth_debug_enabled", False)
    response = client.post("/auth/dev-login")

    assert response.status_code == 404


def test_internal_demo_music_signal_reset_is_debug_only(client, db_session, monkeypatch):
    user = User(
        username="signal-user",
        email="signals@example.com",
        display_name="Signal User",
        password_hash=hash_password("StrongPass123"),
        joined_year=2026,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    playlist = Playlist(user_id=user.id, name="Demo", description=None, gradient=1)
    db_session.add(playlist)
    db_session.commit()
    db_session.refresh(playlist)
    db_session.add_all(
        [
            LikedTrack(user_id=user.id, track_id=1),
            HistoryItem(user_id=user.id, track_id=2),
            FollowedArtist(user_id=user.id, artist_id=3),
            PlaylistTrack(playlist_id=playlist.id, track_id=4, position=1),
            Interaction(user_id=user.id, track_id=5, interaction_type="play", weight=1),
        ]
    )
    db_session.commit()

    response = client.post("/internal/demo/reset-music-signals", headers=internal_headers())

    assert response.status_code == 200
    payload = response.json()
    assert payload["deletedLikes"] >= 1
    assert payload["deletedHistoryItems"] >= 1
    assert payload["deletedFollowedArtists"] >= 1
    assert payload["deletedPlaylists"] >= 1
    assert payload["deletedPlaylistTracks"] >= 1
    assert payload["deletedInteractions"] >= 1
    assert db_session.query(LikedTrack).count() == 0
    assert db_session.query(HistoryItem).count() == 0
    assert db_session.query(FollowedArtist).count() == 0
    assert db_session.query(Playlist).count() == 0
    assert db_session.query(PlaylistTrack).count() == 0
    assert db_session.query(Interaction).count() == 0

    from config import settings

    monkeypatch.setattr(settings, "auth_debug_enabled", False)
    disabled = client.post("/internal/demo/reset-music-signals", headers=internal_headers())
    assert disabled.status_code == 404


def test_protected_endpoint_requires_access_token(client):
    response = client.get("/me")
    assert response.status_code == 401


def test_change_password_requires_current_password_and_clears_cookies(client):
    auth_response = register_user(client)
    access_token = auth_response.json()["accessToken"]

    failed = client.post(
        "/auth/change-password",
        headers={**csrf_headers(client), "Authorization": f"Bearer {access_token}"},
        json={"currentPassword": "wrong-password", "newPassword": "BrandNewPass123"},
    )
    assert failed.status_code == 401
    assert failed.json()["detail"] == "Текущий пароль введён неверно"

    success = client.post(
        "/auth/change-password",
        headers={**csrf_headers(client), "Authorization": f"Bearer {access_token}"},
        json={"currentPassword": "StrongPass123", "newPassword": "BrandNewPass123"},
    )
    assert success.status_code == 200
    assert not get_test_cookie(client, "beatquest_refresh_token")
    assert not get_test_cookie(client, "beatquest_csrf_token")

    old_login = client.post("/auth/login", json={"email": "alice@example.com", "password": "StrongPass123"})
    new_login = client.post("/auth/login", json={"email": "alice@example.com", "password": "BrandNewPass123"})
    mirror_auth_cookies(client)
    assert old_login.status_code == 401
    assert new_login.status_code == 200


def test_password_reset_rejects_same_password(client):
    register_user(client)
    response = client.post("/auth/password-reset/request", json={"email": "alice@example.com"})
    reset_token = extract_token(response.json()["debugResetUrl"])

    confirm = client.post("/auth/password-reset/confirm", json={"token": reset_token, "password": "StrongPass123"})

    assert confirm.status_code == 422
    assert confirm.json()["detail"] == "Новый пароль не должен совпадать со старым"


def test_change_password_rejects_same_password(client):
    auth_response = register_user(client)
    access_token = auth_response.json()["accessToken"]

    response = client.post(
        "/auth/change-password",
        headers={**csrf_headers(client), "Authorization": f"Bearer {access_token}"},
        json={"currentPassword": "StrongPass123", "newPassword": "StrongPass123"},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Новый пароль не должен совпадать со старым"


def test_cleanup_removes_expired_and_revoked_auth_artifacts(db_session):
    user = User(
        username="cleanup-user",
        email="cleanup@example.com",
        display_name="Cleanup User",
        password_hash=hash_password("StrongPass123"),
        joined_year=2026,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    db_session.add_all(
        [
            AuthSession(
                user_id=user.id,
                session_id="expired-session",
                token_jti="expired-jti",
                refresh_token_hash="expired-hash",
                expires_at=now_utc() - timedelta(days=1),
                last_used_at=now_utc(),
            ),
            AuthSession(
                user_id=user.id,
                session_id="revoked-session",
                token_jti="revoked-jti",
                refresh_token_hash="revoked-hash",
                expires_at=now_utc() + timedelta(days=5),
                revoked_at=now_utc(),
                last_used_at=now_utc(),
            ),
            AuthSession(
                user_id=user.id,
                session_id="active-session",
                token_jti="active-jti",
                refresh_token_hash="active-hash",
                expires_at=now_utc() + timedelta(days=5),
                last_used_at=now_utc(),
            ),
        ]
    )
    db_session.add_all(
        [
            PasswordResetToken(
                user_id=user.id,
                token_hash="expired-reset",
                expires_at=now_utc() - timedelta(minutes=1),
            ),
            PasswordResetToken(
                user_id=user.id,
                token_hash="used-reset",
                expires_at=now_utc() + timedelta(minutes=10),
                used_at=now_utc(),
            ),
            PasswordResetToken(
                user_id=user.id,
                token_hash="active-reset",
                expires_at=now_utc() + timedelta(minutes=10),
            ),
        ]
    )
    db_session.commit()

    result = cleanup_expired_auth_artifacts(db_session)

    assert result["deletedAuthSessions"] == 2
    assert result["deletedPasswordResetTokens"] == 2
    assert db_session.query(AuthSession).filter(AuthSession.session_id == "active-session").count() == 1
    assert db_session.query(PasswordResetToken).filter(PasswordResetToken.token_hash == "active-reset").count() == 1
