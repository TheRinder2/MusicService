import engine


def sample_tracks():
    genres = ["Ambient", "Ambient", "Rock", "Rock", "Electronic", "Electronic", "Jazz", "Pop", "Pop", "Indie"]
    tracks = []
    for index in range(1, 21):
        genre = genres[(index - 1) % len(genres)]
        artist_id = ((index - 1) % 7) + 1
        tracks.append(
            {
                "id": index,
                "title": f"Track {index}",
                "artist": f"Artist {artist_id}",
                "artistId": artist_id,
                "album": f"Album {((index - 1) % 5) + 1}",
                "albumId": ((index - 1) % 5) + 1,
                "duration": "3:00",
                "durationSec": 140 + index * 8,
                "gradient": index % 12,
                "genre": genre,
                "plays": str(index * 100),
                "playsCount": index * 100,
                "audioUrl": f"/media/audio/{index}.mp3",
                "coverUrl": None,
                "trackNumber": index,
            }
        )
    return tracks


def sample_signals():
    return {
        "likedTrackIds": [1, 2, 5],
        "historyTrackIds": [3, 4, 6],
        "followedArtistIds": [1, 2],
        "playlistTrackIds": [7, 8],
    }


def test_generate_wave_returns_tracks_for_each_mode():
    tracks = sample_tracks()

    for mode in engine.WAVE_MODES:
        wave = engine.generate_wave(sample_signals(), tracks, mode=mode, limit=8)

        assert wave["mode"] == mode
        assert wave["modelInfo"]["algorithm"] == "hybrid-sklearn-nearest-neighbors"
        assert len(wave["tracks"]) == 8
        assert all("score" in track and track["reasons"] for track in wave["tracks"])


def test_cold_start_wave_falls_back_to_catalog_tracks():
    wave = engine.generate_wave({}, sample_tracks(), mode="energetic", limit=6)

    assert len(wave["tracks"]) == 6
    assert wave["modelInfo"]["signalCount"] == 0


def test_discovery_avoids_filling_queue_with_liked_and_history_tracks():
    signals = sample_signals()
    excluded_ids = set(signals["likedTrackIds"]) | set(signals["historyTrackIds"])

    wave = engine.generate_wave(signals, sample_tracks(), mode="discovery", limit=10)
    excluded_count = sum(1 for track in wave["tracks"] if track["id"] in excluded_ids)

    assert excluded_count <= 2


def test_familiar_is_closer_to_user_profile_than_discovery():
    signals = sample_signals()
    tracks = sample_tracks()
    familiar = engine.generate_wave(signals, tracks, mode="familiar", limit=8)
    discovery = engine.generate_wave(signals, tracks, mode="discovery", limit=8)

    familiar_similarity_reasons = sum(
        1 for track in familiar["tracks"] for reason in track["reasons"] if "Близко" in reason or "привычками" in reason
    )
    discovery_similarity_reasons = sum(
        1 for track in discovery["tracks"] for reason in track["reasons"] if "Близко" in reason or "привычками" in reason
    )

    assert familiar_similarity_reasons >= discovery_similarity_reasons


def test_diversity_limits_single_artist_when_alternatives_exist():
    wave = engine.generate_wave(sample_signals(), sample_tracks(), mode="familiar", limit=10)
    artist_counts = {}
    for track in wave["tracks"]:
        artist_counts[track["artistId"]] = artist_counts.get(track["artistId"], 0) + 1

    assert max(artist_counts.values()) <= 3
