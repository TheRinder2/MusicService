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


def demo_preview_tracks():
    genres = [
        "Pop",
        "Rap/Hip Hop",
        "Rock",
        "Dance",
        "R&B",
        "Alternative",
        "Electro",
        "Jazz",
        "Classical",
        "Metal",
        "Reggae",
        "Soul/Funk",
    ]
    tracks = []
    track_id = 1
    for genre_index, genre in enumerate(genres):
        for item_index in range(1, 18):
            tracks.append(
                {
                    "id": track_id,
                    "title": f"{genre} Preview {item_index}",
                    "artist": f"{genre} Artist {item_index % 6}",
                    "artistId": genre_index * 10 + (item_index % 6) + 1,
                    "album": f"{genre} Album",
                    "albumId": genre_index + 1,
                    "duration": "0:30",
                    "durationSec": 30,
                    "gradient": genre_index % 12,
                    "genre": genre,
                    "plays": "0",
                    "playsCount": 0,
                    "audioUrl": f"/media/audio/{track_id}.mp3",
                    "coverUrl": None,
                    "trackNumber": item_index,
                }
            )
            track_id += 1
    return tracks


def demo_preview_signals():
    tracks = demo_preview_tracks()
    electro_dance_ids = [track["id"] for track in tracks if track["genre"] in {"Electro", "Dance"}]
    electro_dance_artist_ids = [track["artistId"] for track in tracks if track["genre"] in {"Electro", "Dance"}]
    return {
        "likedTrackIds": electro_dance_ids[:12],
        "historyTrackIds": electro_dance_ids[4:28],
        "followedArtistIds": sorted(set(electro_dance_artist_ids[:8])),
        "playlistTrackIds": electro_dance_ids[8:26],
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


def test_energy_proxy_uses_genre_when_preview_durations_match():
    tracks = [
        {**sample_tracks()[0], "id": 101, "genre": "Classical", "durationSec": 30, "gradient": 1, "playsCount": 10},
        {**sample_tracks()[1], "id": 102, "genre": "Dance", "durationSec": 30, "gradient": 10, "playsCount": 10},
    ]

    calm = engine.generate_wave({}, tracks, mode="calm", limit=2)
    energetic = engine.generate_wave({}, tracks, mode="energetic", limit=2)

    assert calm["tracks"][0]["genre"] == "Classical"
    assert energetic["tracks"][0]["genre"] == "Dance"


def test_preview_wave_modes_do_not_collapse_to_same_queue():
    tracks = demo_preview_tracks()
    signals = demo_preview_signals()
    queues = {
        mode: [track["id"] for track in engine.generate_wave(signals, tracks, mode=mode, limit=12, seed=42)["tracks"]]
        for mode in engine.WAVE_MODES
    }

    assert len({tuple(queue) for queue in queues.values()}) == len(engine.WAVE_MODES)
    assert queues["calm"] != queues["energetic"]
    assert queues["focus"] != queues["energetic"]


def test_preview_wave_modes_follow_mood_profiles():
    tracks = demo_preview_tracks()
    signals = demo_preview_signals()

    calm = engine.generate_wave(signals, tracks, mode="calm", limit=10, seed=101)["tracks"]
    energetic = engine.generate_wave(signals, tracks, mode="energetic", limit=10, seed=101)["tracks"]
    focus = engine.generate_wave(signals, tracks, mode="focus", limit=10, seed=101)["tracks"]

    calm_low_energy = {"Classical", "Jazz", "Reggae", "Soul/Funk", "R&B"}
    energetic_high_energy = {"Dance", "Electro", "Rock", "Metal", "Rap/Hip Hop"}
    focus_extremes = {"Metal", "Dance", "Rap/Hip Hop"}

    assert sum(1 for track in calm[:8] if track["genre"] in calm_low_energy) >= 6
    assert sum(1 for track in energetic[:8] if track["genre"] in energetic_high_energy) >= 6
    assert sum(1 for track in focus[:8] if track["genre"] in focus_extremes) <= 2


def test_wave_seed_controls_reroll_without_breaking_mode_profile():
    tracks = demo_preview_tracks()
    signals = demo_preview_signals()

    first = engine.generate_wave(signals, tracks, mode="calm", limit=12, seed=1)
    second = engine.generate_wave(signals, tracks, mode="calm", limit=12, seed=2)
    repeated = engine.generate_wave(signals, tracks, mode="calm", limit=12, seed=1)

    first_ids = [track["id"] for track in first["tracks"]]
    second_ids = [track["id"] for track in second["tracks"]]
    repeated_ids = [track["id"] for track in repeated["tracks"]]
    calm_low_energy = {"Classical", "Jazz", "Reggae", "Soul/Funk", "R&B"}

    assert first_ids == repeated_ids
    assert first_ids != second_ids
    assert sum(1 for track in first["tracks"][:8] if track["genre"] in calm_low_energy) >= 6
    assert sum(1 for track in second["tracks"][:8] if track["genre"] in calm_low_energy) >= 6


def test_audio_features_override_genre_fallback_for_wave_mood():
    calm_track = {
        **demo_preview_tracks()[0],
        "id": 500,
        "genre": "Metal",
        "audioFeatures": {"calmScore": 0.95, "energeticScore": 0.08, "focusScore": 0.62},
    }
    energetic_mistagged_track = {
        **demo_preview_tracks()[1],
        "id": 501,
        "genre": "Soul/Funk",
        "audioFeatures": {"calmScore": 0.05, "energeticScore": 0.96, "focusScore": 0.12},
    }
    focus_track = {
        **demo_preview_tracks()[2],
        "id": 502,
        "genre": "Dance",
        "audioFeatures": {"calmScore": 0.42, "energeticScore": 0.30, "focusScore": 0.91},
    }
    tracks = demo_preview_tracks()[:20] + [calm_track, energetic_mistagged_track, focus_track]

    calm = engine.generate_wave({}, tracks, mode="calm", limit=8, seed=10)["tracks"]
    energetic = engine.generate_wave({}, tracks, mode="energetic", limit=8, seed=10)["tracks"]
    focus = engine.generate_wave({}, tracks, mode="focus", limit=8, seed=10)["tracks"]

    assert calm_track["id"] in [track["id"] for track in calm[:4]]
    assert energetic_mistagged_track["id"] not in [track["id"] for track in calm]
    assert energetic_mistagged_track["id"] in [track["id"] for track in energetic[:4]]
    assert focus_track["id"] in [track["id"] for track in focus[:4]]
