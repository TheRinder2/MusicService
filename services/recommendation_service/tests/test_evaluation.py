import json
from pathlib import Path
import sys

import evaluation
import pytest

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.evaluate_recommendations import write_outputs  # noqa: E402
from scripts import render_recommendation_evaluation_report as report_renderer  # noqa: E402


def test_split_holdout_keeps_followed_artists_observed():
    signals = {
        "likedTrackIds": [1, 2, 3, 4, 5],
        "historyTrackIds": [6, 7, 8, 9, 10],
        "playlistTrackIds": [11, 12],
        "followedArtistIds": [101, 102],
    }

    case = evaluation.split_holdout(7, signals)

    assert isinstance(case, evaluation.HoldoutCase)
    assert len(case.holdout_track_ids) == 4
    assert case.holdout_track_ids == [9, 10, 11, 12]
    assert case.observed.followed_artist_ids == [101, 102]
    assert set(case.holdout_track_ids).isdisjoint(case.observed.liked_track_ids)
    assert set(case.holdout_track_ids).isdisjoint(case.observed.history_track_ids)
    assert set(case.holdout_track_ids).isdisjoint(case.observed.playlist_track_ids)


def test_split_holdout_marks_small_profiles_as_insufficient():
    result = evaluation.split_holdout(1, {"likedTrackIds": [1, 2], "historyTrackIds": [], "playlistTrackIds": [], "followedArtistIds": []})

    assert isinstance(result, evaluation.InsufficientDataUser)
    assert result.signal_count == 2


def test_ranking_metrics_match_synthetic_case():
    recommended = [10, 20, 30, 40, 50]
    holdout = [20, 50, 99]
    observed = {10, 40}

    metrics = evaluation.ranking_metrics(recommended, holdout, observed, k=5)

    assert metrics["precision_at_k"] == 0.4
    assert metrics["recall_at_k"] == 2 / 3
    assert metrics["hit_rate_at_k"] == 1.0
    assert round(metrics["ndcg_at_k"], 4) == 0.4776
    assert metrics["no_repeat_rate_at_k"] == 0.6


def test_fixture_evaluation_runs_end_to_end_and_writes_summary(tmp_path):
    tracks, users, labels = evaluation.fixture_dataset(["electro", "rock", "calm"])

    payload = evaluation.evaluate_recommendations(tracks, users, top_k=10, seed=11, labels=labels, source="fixture")
    write_outputs(payload, tmp_path)
    saved = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))

    assert saved["summary"]["evaluatedUsers"] == 3
    assert saved["summary"]["catalogSize"] == len(tracks)
    assert not (tmp_path / "per_user.csv").exists()
    assert not (tmp_path / "per_mode.csv").exists()
    assert {row["target"] for row in saved["per_mode"]} == set(evaluation.DEFAULT_TARGETS)


def test_wave_specific_metrics_distinguish_discovery_and_familiar():
    tracks, users, labels = evaluation.fixture_dataset(["electro", "calm"])

    payload = evaluation.evaluate_recommendations(tracks, users, top_k=10, seed=5, labels=labels, source="fixture")
    by_target = {row["target"]: row for row in payload.per_mode}

    assert by_target["discovery"]["mode_metrics"]["new_artist_rate_at_k"] >= by_target["familiar"]["artist_diversity_at_k"] * 0.5
    assert by_target["familiar"]["mode_metrics"]["avg_profile_similarity"] > 0
    assert by_target["calm"]["mode_metrics"]["avg_calmScore"] > by_target["energetic"]["mode_metrics"].get("avg_calmScore", 0)
    assert by_target["energetic"]["mode_metrics"]["avg_energeticScore"] > by_target["calm"]["mode_metrics"].get("avg_energeticScore", 0)


def test_wave_uplift_metrics_are_positive_for_matching_fixture_modes():
    tracks, users, labels = evaluation.fixture_dataset(["electro", "calm"])

    payload = evaluation.evaluate_recommendations(tracks, users, top_k=10, seed=5, labels=labels, source="fixture")
    by_target = {row["target"]: row for row in payload.per_mode}

    assert by_target["calm"]["mode_metrics"]["calm_uplift"] > 0
    assert by_target["energetic"]["mode_metrics"]["energetic_uplift"] > 0
    assert by_target["focus"]["mode_metrics"]["focus_uplift"] > 0
    assert payload.summary["catalogAudioBaselines"]["calmScore"] > 0


def test_report_renderer_writes_only_two_diploma_graphs(tmp_path, monkeypatch):
    tracks, users, labels = evaluation.fixture_dataset(["electro", "rock", "calm"])
    payload = evaluation.evaluate_recommendations(tracks, users, top_k=10, seed=11, labels=labels, source="fixture")
    write_outputs(payload, tmp_path)
    monkeypatch.setattr(
        report_renderer,
        "collect_system_metrics",
        lambda base_url: {
            "baseUrl": base_url,
            "endpoints": [
                {"label": "Каталог", "p50Ms": 18.0, "p95Ms": 30.0, "successRate": 1.0},
                {"label": "Главная", "p50Ms": 28.0, "p95Ms": 45.0, "successRate": 1.0},
                {"label": "Рекомендации", "p50Ms": 50.0, "p95Ms": 80.0, "successRate": 1.0},
                {"label": "Волна", "p50Ms": 70.0, "p95Ms": 110.0, "successRate": 1.0},
            ],
            "throughput": [
                {"concurrency": 1, "requestsPerSecond": 12.0, "successRate": 1.0},
                {"concurrency": 2, "requestsPerSecond": 21.0, "successRate": 1.0},
                {"concurrency": 4, "requestsPerSecond": 32.0, "successRate": 1.0},
                {"concurrency": 8, "requestsPerSecond": 48.0, "successRate": 1.0},
                {"concurrency": 16, "requestsPerSecond": 61.0, "successRate": 1.0},
                {"concurrency": 24, "requestsPerSecond": 66.0, "successRate": 1.0},
                {"concurrency": 32, "requestsPerSecond": 67.0, "successRate": 1.0},
            ],
        },
    )

    report_renderer.build_report(tmp_path, "http://localhost/api", skip_system_probe=False)
    saved = report_renderer.load_payload(tmp_path / "summary.json")
    quality_rows = report_renderer.recommendation_quality_rows(saved)

    assert {row["target"] for row in quality_rows} == {"calm", "energetic", "focus", "discovery", "familiar"}
    assert all(row["baseline"] >= 0 for row in quality_rows)
    assert (tmp_path / "recommendation_quality.png").exists()
    assert (tmp_path / "system_quality.png").exists()
    assert (tmp_path / "system_metrics.json").exists()
    assert not (tmp_path / "report.html").exists()


def test_report_renderer_requires_summary_json(tmp_path):
    with pytest.raises(SystemExit) as exc:
        report_renderer.build_report(tmp_path, "http://localhost/api", skip_system_probe=True)

    assert "summary.json" in str(exc.value)


def test_report_renderer_requires_cached_system_metrics_when_skipping_probe(tmp_path):
    tracks, users, labels = evaluation.fixture_dataset(["electro", "rock", "calm"])
    payload = evaluation.evaluate_recommendations(tracks, users, top_k=10, seed=11, labels=labels, source="fixture")
    write_outputs(payload, tmp_path)

    with pytest.raises(SystemExit) as exc:
        report_renderer.build_report(tmp_path, "http://localhost/api", skip_system_probe=True)

    assert "system_metrics.json" in str(exc.value)
