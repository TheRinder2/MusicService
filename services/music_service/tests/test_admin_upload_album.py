import io
import json
import wave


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


def build_album_request(
    *,
    manifest_tracks,
    audio_files,
    track_cover_files=None,
    artist_name="Album Tester",
    album_title="Road Signals",
    genre_name="Electronic",
    year=2026,
    gradient=4,
):
    files = [
        ("album_cover_file", ("album-cover.png", b"album-cover", "image/png")),
    ]
    files.extend(("audio_files", item) for item in audio_files)
    files.extend(("track_cover_files", item) for item in (track_cover_files or []))

    data = {
        "artist_name": artist_name,
        "album_title": album_title,
        "genre_name": genre_name,
        "year": str(year),
        "gradient": str(gradient),
        "manifest": json.dumps({"tracks": manifest_tracks}),
    }
    return data, files


def test_upload_album_imports_tracks_with_album_and_track_covers(client, uploaded_assets):
    wav_one = make_wav_bytes()
    wav_two = make_wav_bytes(2)
    data, files = build_album_request(
        manifest_tracks=[
            {"clientFileName": "01 - Intro.wav", "title": "Intro", "trackNumber": 1},
            {"clientFileName": "02 - Night Drive.wav", "title": "Night Drive", "trackNumber": 2},
        ],
        audio_files=[
            ("01 - Intro.wav", wav_one, "audio/wav"),
            ("02 - Night Drive.wav", wav_two, "audio/wav"),
        ],
        track_cover_files=[
            ("01 - Intro.webp", b"track-cover", "image/webp"),
        ],
    )

    response = client.post(
        "/admin/upload-album",
        headers={"X-Admin-Token": "test-admin-token"},
        data=data,
        files=files,
    )

    assert response.status_code == 201
    payload = response.json()
    assert len(payload) == 2
    assert payload[0]["title"] == "Intro"
    assert payload[0]["coverUrl"].startswith("/media/covers/tracks/uploads/album-tester-road-signals-intro.webp")
    assert payload[1]["title"] == "Night Drive"
    assert payload[1]["coverUrl"].startswith("/media/covers/albums/uploads/album-tester-road-signals.png")
    assert payload[0]["albumId"] == payload[1]["albumId"]
    assert payload[0]["artistId"] == payload[1]["artistId"]
    assert "covers/albums/uploads/album-tester-road-signals.png" in uploaded_assets
    assert "covers/tracks/uploads/album-tester-road-signals-intro.webp" in uploaded_assets


def test_upload_album_rejects_manifest_audio_count_mismatch(client):
    data, files = build_album_request(
        manifest_tracks=[
            {"clientFileName": "01 - Intro.wav", "title": "Intro", "trackNumber": 1},
            {"clientFileName": "02 - Night Drive.wav", "title": "Night Drive", "trackNumber": 2},
        ],
        audio_files=[
            ("01 - Intro.wav", make_wav_bytes(), "audio/wav"),
        ],
    )

    response = client.post(
        "/admin/upload-album",
        headers={"X-Admin-Token": "test-admin-token"},
        data=data,
        files=files,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Manifest tracks count must match audio_files count"


def test_upload_album_rejects_duplicate_track_for_artist(client):
    first_data, first_files = build_album_request(
        manifest_tracks=[
            {"clientFileName": "01 - Intro.wav", "title": "Intro", "trackNumber": 1},
        ],
        audio_files=[
            ("01 - Intro.wav", make_wav_bytes(), "audio/wav"),
        ],
    )
    first_response = client.post(
        "/admin/upload-album",
        headers={"X-Admin-Token": "test-admin-token"},
        data=first_data,
        files=first_files,
    )
    assert first_response.status_code == 201

    second_data, second_files = build_album_request(
        manifest_tracks=[
            {"clientFileName": "03 - Intro.wav", "title": "Intro", "trackNumber": 3},
        ],
        audio_files=[
            ("03 - Intro.wav", make_wav_bytes(), "audio/wav"),
        ],
        album_title="Night Shift",
    )
    second_response = client.post(
        "/admin/upload-album",
        headers={"X-Admin-Token": "test-admin-token"},
        data=second_data,
        files=second_files,
    )

    assert second_response.status_code == 409
    assert second_response.json()["detail"] == "Track with this title already exists for the artist"


def test_upload_album_matches_track_cover_by_stem_even_with_different_extension(client):
    data, files = build_album_request(
        manifest_tracks=[
            {"clientFileName": "07 - Skyline.flac", "title": "Skyline", "trackNumber": 7},
        ],
        audio_files=[
            ("07 - Skyline.flac", make_wav_bytes(), "audio/flac"),
        ],
        track_cover_files=[
            ("07 - Skyline.jpg", b"cover-by-stem", "image/jpeg"),
        ],
    )

    response = client.post(
        "/admin/upload-album",
        headers={"X-Admin-Token": "test-admin-token"},
        data=data,
        files=files,
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload[0]["coverUrl"].startswith("/media/covers/tracks/uploads/album-tester-road-signals-skyline.jpg")


def test_upload_album_reuses_existing_artist_and_album(client):
    first_data, first_files = build_album_request(
        manifest_tracks=[
            {"clientFileName": "01 - Intro.wav", "title": "Intro", "trackNumber": 1},
        ],
        audio_files=[
            ("01 - Intro.wav", make_wav_bytes(), "audio/wav"),
        ],
    )
    first_response = client.post(
        "/admin/upload-album",
        headers={"X-Admin-Token": "test-admin-token"},
        data=first_data,
        files=first_files,
    )
    assert first_response.status_code == 201
    first_track = first_response.json()[0]

    second_data, second_files = build_album_request(
        manifest_tracks=[
            {"clientFileName": "02 - Lights.wav", "title": "Lights", "trackNumber": 2},
        ],
        audio_files=[
            ("02 - Lights.wav", make_wav_bytes(), "audio/wav"),
        ],
    )
    second_response = client.post(
        "/admin/upload-album",
        headers={"X-Admin-Token": "test-admin-token"},
        data=second_data,
        files=second_files,
    )

    assert second_response.status_code == 201
    second_track = second_response.json()[0]
    assert second_track["artistId"] == first_track["artistId"]
    assert second_track["albumId"] == first_track["albumId"]
