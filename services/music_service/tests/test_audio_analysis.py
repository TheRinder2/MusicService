from test_admin_upload_album import make_wav_bytes


def upload_track(client):
    response = client.post(
        "/admin/upload-track",
        headers={"X-Admin-Token": "test-admin-token"},
        data={
            "title": "Signal Test",
            "artist_name": "Analyzer",
            "album_title": "Features",
            "genre_name": "Electronic",
            "year": "2026",
            "gradient": "4",
            "track_number": "1",
        },
        files={"audio_file": ("signal.wav", make_wav_bytes(), "audio/wav")},
    )
    assert response.status_code == 201
    return response.json()


def test_admin_audio_analysis_saves_and_returns_features(client, monkeypatch):
    track = upload_track(client)

    def fake_request_audio_analysis(_track):
        return {
            "tempoBpm": 128.0,
            "rmsEnergy": 0.12,
            "loudnessProxy": -18.0,
            "spectralCentroid": 2200.0,
            "spectralBandwidth": 1800.0,
            "zeroCrossingRate": 0.08,
            "onsetStrength": 1.5,
            "rhythmDensity": 3.2,
            "dynamicRange": 8.0,
            "calmScore": 0.12,
            "energeticScore": 0.89,
            "focusScore": 0.42,
            "analyzerVersion": "audio-wave-v1",
        }

    import main as music_main

    monkeypatch.setattr(music_main, "request_audio_analysis", fake_request_audio_analysis)
    response = client.post(
        f"/admin/tracks/{track['id']}/analyze-audio",
        headers={"X-Admin-Token": "test-admin-token"},
    )

    assert response.status_code == 200
    assert response.json()["energeticScore"] == 0.89

    fetched = client.get(f"/tracks/{track['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["audioFeatures"]["tempoBpm"] == 128.0


def test_audio_analysis_overview_counts_missing_and_analyzed(client, monkeypatch):
    track = upload_track(client)

    import main as music_main

    monkeypatch.setattr(
        music_main,
        "request_audio_analysis",
        lambda _track: {
            "tempoBpm": 90,
            "rmsEnergy": 0.04,
            "loudnessProxy": -24,
            "spectralCentroid": 1200,
            "spectralBandwidth": 900,
            "zeroCrossingRate": 0.03,
            "onsetStrength": 0.4,
            "rhythmDensity": 0.8,
            "dynamicRange": 5.0,
            "calmScore": 0.82,
            "energeticScore": 0.18,
            "focusScore": 0.66,
            "analyzerVersion": "audio-wave-v1",
        },
    )
    client.post(f"/admin/tracks/{track['id']}/analyze-audio", headers={"X-Admin-Token": "test-admin-token"})

    overview = client.get("/admin/audio-analysis/overview", headers={"X-Admin-Token": "test-admin-token"})

    assert overview.status_code == 200
    assert overview.json()["trackCount"] == 1
    assert overview.json()["analyzedCount"] == 1
    assert overview.json()["missingCount"] == 0
