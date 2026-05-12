from __future__ import annotations

from dataclasses import asdict
from math import log2
import random
from statistics import mean
from typing import Any

import engine
from evaluation_schemas import (
    AggregateResult,
    EvaluationRun,
    HoldoutCase,
    InsufficientDataUser,
    ObservedProfile,
    PerUserResult,
    ReportPayload,
)


BASE_TARGET = "base"
WAVE_TARGETS = tuple(engine.WAVE_MODES.keys())
DEFAULT_TARGETS = (BASE_TARGET, *WAVE_TARGETS)
MODE_AUDIO_FIELDS = {
    "calm": "calmScore",
    "energetic": "energeticScore",
    "focus": "focusScore",
}
MODE_UPLIFT_FIELDS = {
    "calm": "calm_uplift",
    "energetic": "energetic_uplift",
    "focus": "focus_uplift",
}


def unique_preserve_order(values: list[int]) -> list[int]:
    seen: set[int] = set()
    result: list[int] = []
    for value in values:
        normalized = engine._safe_int(value)
        if normalized and normalized not in seen:
            result.append(normalized)
            seen.add(normalized)
    return result


def track_signal_ids(signals: dict[str, Any]) -> list[int]:
    return unique_preserve_order(
        [
            *signals.get("likedTrackIds", []),
            *signals.get("historyTrackIds", []),
            *signals.get("playlistTrackIds", []),
        ]
    )


def split_holdout(
    user_id: int,
    signals: dict[str, Any],
    *,
    source: str = "live",
    label: str | None = None,
    min_signals: int = 10,
    holdout_fraction: float = 0.30,
    min_holdout: int = 3,
    max_holdout: int = 10,
    seed: int = 42,
    shuffle: bool = False,
) -> HoldoutCase | InsufficientDataUser:
    candidate_ids = track_signal_ids(signals)
    if len(candidate_ids) < min_signals:
        return InsufficientDataUser(
            user_id=user_id,
            signal_count=len(candidate_ids),
            reason=f"Need at least {min_signals} track-based signals",
            source=source,
            label=label,
        )

    ordered_ids = list(candidate_ids)
    if shuffle:
        rng = random.Random(seed + user_id)
        rng.shuffle(ordered_ids)

    holdout_size = min(max_holdout, max(min_holdout, round(len(ordered_ids) * holdout_fraction)))
    holdout_ids = set(ordered_ids[-holdout_size:])

    observed = ObservedProfile(
        user_id=user_id,
        liked_track_ids=[track_id for track_id in signals.get("likedTrackIds", []) if engine._safe_int(track_id) not in holdout_ids],
        history_track_ids=[track_id for track_id in signals.get("historyTrackIds", []) if engine._safe_int(track_id) not in holdout_ids],
        playlist_track_ids=[track_id for track_id in signals.get("playlistTrackIds", []) if engine._safe_int(track_id) not in holdout_ids],
        followed_artist_ids=list(signals.get("followedArtistIds", [])),
        source=source,
        label=label,
    )
    return HoldoutCase(
        user_id=user_id,
        observed=observed,
        holdout_track_ids=list(ordered_ids[-holdout_size:]),
        original_signal_count=len(candidate_ids),
        source=source,
        label=label,
    )


def build_evaluation_run(
    users_signals: dict[int, dict[str, Any]],
    *,
    source: str = "live",
    labels: dict[int, str] | None = None,
    seed: int = 42,
    shuffle: bool = False,
) -> EvaluationRun:
    run = EvaluationRun()
    labels = labels or {}
    for user_id, signals in sorted(users_signals.items()):
        result = split_holdout(user_id, signals, source=source, label=labels.get(user_id), seed=seed, shuffle=shuffle)
        if isinstance(result, HoldoutCase):
            run.cases.append(result)
        else:
            run.insufficient.append(result)
    return run


def precision_at_k(recommended_ids: list[int], holdout_ids: set[int], k: int) -> float:
    top_ids = recommended_ids[:k]
    if not top_ids:
        return 0.0
    return sum(1 for track_id in top_ids if track_id in holdout_ids) / len(top_ids)


def recall_at_k(recommended_ids: list[int], holdout_ids: set[int], k: int) -> float:
    if not holdout_ids:
        return 0.0
    return sum(1 for track_id in recommended_ids[:k] if track_id in holdout_ids) / len(holdout_ids)


def hit_rate_at_k(recommended_ids: list[int], holdout_ids: set[int], k: int) -> float:
    return 1.0 if any(track_id in holdout_ids for track_id in recommended_ids[:k]) else 0.0


def ndcg_at_k(recommended_ids: list[int], holdout_ids: set[int], k: int) -> float:
    dcg = 0.0
    for index, track_id in enumerate(recommended_ids[:k], start=1):
        if track_id in holdout_ids:
            dcg += 1.0 / log2(index + 1)
    ideal_hits = min(len(holdout_ids), k)
    if ideal_hits == 0:
        return 0.0
    ideal_dcg = sum(1.0 / log2(index + 1) for index in range(1, ideal_hits + 1))
    return dcg / ideal_dcg


def no_repeat_rate_at_k(recommended_ids: list[int], observed_ids: set[int], k: int) -> float:
    top_ids = recommended_ids[:k]
    if not top_ids:
        return 0.0
    return sum(1 for track_id in top_ids if track_id not in observed_ids) / len(top_ids)


def diversity_at_k(recommended_tracks: list[dict], field: str, k: int) -> float:
    top_tracks = recommended_tracks[:k]
    if not top_tracks:
        return 0.0
    values = {str(track.get(field) or "") for track in top_tracks}
    return len(values) / len(top_tracks)


def ranking_metrics(recommended_ids: list[int], holdout_ids: list[int], observed_ids: set[int], k: int) -> dict[str, float]:
    holdout_set = set(holdout_ids)
    return {
        "precision_at_k": precision_at_k(recommended_ids, holdout_set, k),
        "recall_at_k": recall_at_k(recommended_ids, holdout_set, k),
        "hit_rate_at_k": hit_rate_at_k(recommended_ids, holdout_set, k),
        "ndcg_at_k": ndcg_at_k(recommended_ids, holdout_set, k),
        "no_repeat_rate_at_k": no_repeat_rate_at_k(recommended_ids, observed_ids, k),
    }


def _track_id(track: dict) -> int:
    return engine._safe_int(track.get("id"))


def _observed_ids(profile: ObservedProfile) -> set[int]:
    return set(profile.liked_track_ids) | set(profile.history_track_ids) | set(profile.playlist_track_ids)


def _observed_artist_ids(profile: ObservedProfile, tracks_by_id: dict[int, dict]) -> set[int]:
    artist_ids = set(profile.followed_artist_ids)
    for track_id in _observed_ids(profile):
        track = tracks_by_id.get(track_id)
        if track:
            artist_ids.add(engine._safe_int(track.get("artistId")))
    return {artist_id for artist_id in artist_ids if artist_id}


def _baseline_tracks(case: HoldoutCase, tracks: list[dict], k: int) -> list[dict]:
    ordered = [track for track in sorted(tracks, key=_track_id) if _track_id(track)]
    if not ordered:
        return []
    start = (case.user_id * 7) % len(ordered)
    rotated = [*ordered[start:], *ordered[:start]]
    observed_ids = _observed_ids(case.observed)
    baseline = [track for track in rotated if _track_id(track) not in observed_ids][:k]
    return baseline or rotated[:k]


def _profile_similarities(profile: ObservedProfile, tracks: list[dict]) -> dict[int, float]:
    model = engine.build_recommendation_model(profile.to_signals(), tracks)
    if model is None:
        return {}
    similarities = engine._similarity_scores(model)
    return {_track_id(track): float(similarities[index]) for index, track in enumerate(model.tracks)}


def catalog_audio_baselines(tracks: list[dict]) -> dict[str, float]:
    baselines: dict[str, float] = {}
    for field in MODE_AUDIO_FIELDS.values():
        values = [
            engine._safe_float(features.get(field))
            for track in tracks
            if isinstance((features := track.get("audioFeatures")), dict) and features.get(field) is not None
        ]
        baselines[field] = mean(values) if values else 0.0
    return baselines


def _alignment_for_audio_mode(mode: str, track: dict, tracks: list[dict]) -> bool:
    features = track.get("audioFeatures") if isinstance(track.get("audioFeatures"), dict) else None
    if features:
        if mode == "calm":
            return engine._safe_float(features.get("calmScore")) >= 0.45 and engine._safe_float(features.get("energeticScore")) <= 0.62
        if mode == "energetic":
            return engine._safe_float(features.get("energeticScore")) >= 0.60
        if mode == "focus":
            return engine._safe_float(features.get("focusScore")) >= 0.55 and engine._safe_float(features.get("energeticScore")) <= 0.72
    max_plays = max((engine._safe_int(item.get("playsCount")) for item in tracks), default=1) or 1
    max_duration = max((engine._safe_int(item.get("durationSec")) for item in tracks), default=1) or 1
    energy = engine._energy_proxy(track, max_plays, max_duration)
    if mode == "calm":
        return energy <= 0.45
    if mode == "energetic":
        return energy >= 0.65
    if mode == "focus":
        return 0.35 <= energy <= 0.68
    return False


def wave_mode_metrics(
    target: str,
    recommended_tracks: list[dict],
    case: HoldoutCase,
    tracks: list[dict],
    k: int,
    audio_baselines: dict[str, float],
) -> dict[str, float]:
    top_tracks = recommended_tracks[:k]
    if not top_tracks:
        return {}
    tracks_by_id = {_track_id(track): track for track in tracks}
    observed_ids = _observed_ids(case.observed)
    observed_artist_ids = _observed_artist_ids(case.observed, tracks_by_id)

    if target in MODE_AUDIO_FIELDS:
        field = MODE_AUDIO_FIELDS[target]
        audio_scores = [
            engine._safe_float((track.get("audioFeatures") or {}).get(field))
            for track in top_tracks
            if isinstance(track.get("audioFeatures"), dict)
        ]
        avg_score = mean(audio_scores) if audio_scores else 0.0
        baseline = audio_baselines.get(field, 0.0)
        aligned = sum(1 for track in top_tracks if _alignment_for_audio_mode(target, track, tracks))
        return {
            f"avg_{field}": avg_score,
            f"catalog_avg_{field}": baseline,
            MODE_UPLIFT_FIELDS[target]: avg_score - baseline,
            "mode_alignment_rate_at_k": aligned / len(top_tracks),
        }

    similarities = _profile_similarities(case.observed, tracks)
    similarity_values = [similarities.get(_track_id(track), 0.0) for track in top_tracks]
    baseline_tracks = _baseline_tracks(case, tracks, k)
    baseline_similarity_values = [similarities.get(_track_id(track), 0.0) for track in baseline_tracks]
    if target == "discovery":
        return {
            "new_artist_rate_at_k": sum(1 for track in top_tracks if engine._safe_int(track.get("artistId")) not in observed_artist_ids) / len(top_tracks),
            "new_track_rate_at_k": sum(1 for track in top_tracks if _track_id(track) not in observed_ids) / len(top_tracks),
            "avg_profile_distance": 1.0 - (mean(similarity_values) if similarity_values else 0.0),
            "baseline_new_artist_rate_at_k": sum(1 for track in baseline_tracks if engine._safe_int(track.get("artistId")) not in observed_artist_ids) / len(baseline_tracks) if baseline_tracks else 0.0,
            "baseline_new_track_rate_at_k": sum(1 for track in baseline_tracks if _track_id(track) not in observed_ids) / len(baseline_tracks) if baseline_tracks else 0.0,
        }
    if target == "familiar":
        reason_hits = 0
        for track in top_tracks:
            joined = " ".join(track.get("reasons") or []).casefold()
            if "привыч" in joined or "лайк" in joined or "истори" in joined:
                reason_hits += 1
        return {
            "avg_profile_similarity": mean(similarity_values) if similarity_values else 0.0,
            "baseline_avg_profile_similarity": mean(baseline_similarity_values) if baseline_similarity_values else 0.0,
            "habit_reason_rate_at_k": reason_hits / len(top_tracks),
        }
    return {}


def evaluate_case(
    case: HoldoutCase,
    tracks: list[dict],
    target: str,
    *,
    top_k: int = 10,
    seed: int = 42,
    audio_baselines: dict[str, float] | None = None,
) -> PerUserResult:
    if target == BASE_TARGET:
        recommendations = engine.generate_recommendations(case.observed.to_signals(), tracks, top_n=top_k)
    else:
        recommendations = engine.generate_wave(case.observed.to_signals(), tracks, mode=target, limit=top_k, seed=seed + case.user_id)["tracks"]

    recommended_ids = [_track_id(track) for track in recommendations]
    observed_ids = _observed_ids(case.observed)
    metrics = ranking_metrics(recommended_ids, case.holdout_track_ids, observed_ids, top_k)
    audio_baselines = audio_baselines or catalog_audio_baselines(tracks)
    mode_metrics = wave_mode_metrics(target, recommendations, case, tracks, top_k, audio_baselines) if target != BASE_TARGET else {}
    return PerUserResult(
        user_id=case.user_id,
        source=case.source,
        label=case.label or f"User {case.user_id}",
        target=target,
        precision_at_k=metrics["precision_at_k"],
        recall_at_k=metrics["recall_at_k"],
        hit_rate_at_k=metrics["hit_rate_at_k"],
        ndcg_at_k=metrics["ndcg_at_k"],
        no_repeat_rate_at_k=metrics["no_repeat_rate_at_k"],
        artist_diversity_at_k=diversity_at_k(recommendations, "artistId", top_k),
        genre_diversity_at_k=diversity_at_k(recommendations, "genre", top_k),
        recommended_track_ids=recommended_ids,
        holdout_track_ids=list(case.holdout_track_ids),
        mode_metrics=mode_metrics,
    )


def aggregate_results(results: list[PerUserResult], tracks: list[dict], top_k: int) -> list[AggregateResult]:
    catalog_ids = {_track_id(track) for track in tracks if _track_id(track)}
    aggregates: list[AggregateResult] = []
    for target in DEFAULT_TARGETS:
        target_results = [result for result in results if result.target == target]
        if not target_results:
            continue
        recommended_catalog_ids = {track_id for result in target_results for track_id in result.recommended_track_ids[:top_k]}
        mode_metric_keys = sorted({key for result in target_results for key in result.mode_metrics})
        aggregates.append(
            AggregateResult(
                target=target,
                user_count=len(target_results),
                precision_at_k=mean(result.precision_at_k for result in target_results),
                recall_at_k=mean(result.recall_at_k for result in target_results),
                hit_rate_at_k=mean(result.hit_rate_at_k for result in target_results),
                ndcg_at_k=mean(result.ndcg_at_k for result in target_results),
                no_repeat_rate_at_k=mean(result.no_repeat_rate_at_k for result in target_results),
                artist_diversity_at_k=mean(result.artist_diversity_at_k for result in target_results),
                genre_diversity_at_k=mean(result.genre_diversity_at_k for result in target_results),
                catalog_coverage_at_k=(len(recommended_catalog_ids) / len(catalog_ids)) if catalog_ids else 0.0,
                mode_metrics={
                    key: mean(result.mode_metrics.get(key, 0.0) for result in target_results)
                    for key in mode_metric_keys
                },
            )
        )
    return aggregates


def evaluate_recommendations(
    tracks: list[dict],
    users_signals: dict[int, dict[str, Any]],
    *,
    top_k: int = 10,
    seed: int = 42,
    include_wave: bool = True,
    source: str = "live",
    labels: dict[int, str] | None = None,
) -> ReportPayload:
    run = build_evaluation_run(users_signals, source=source, labels=labels, seed=seed)
    targets = DEFAULT_TARGETS if include_wave else (BASE_TARGET,)
    audio_baselines = catalog_audio_baselines(tracks)
    per_user_results = [
        evaluate_case(case, tracks, target, top_k=top_k, seed=seed, audio_baselines=audio_baselines)
        for case in run.cases
        for target in targets
    ]
    aggregates = aggregate_results(per_user_results, tracks, top_k)
    total_users = len(users_signals)
    summary = {
        "topK": top_k,
        "seed": seed,
        "source": source,
        "catalogSize": len(tracks),
        "totalUsers": total_users,
        "evaluatedUsers": len(run.cases),
        "insufficientUsers": [asdict(item) for item in run.insufficient],
        "userCoverage": (len(run.cases) / total_users) if total_users else 0.0,
        "targets": [aggregate.target for aggregate in aggregates],
        "catalogAudioBaselines": audio_baselines,
        "rankingTargets": [BASE_TARGET, "familiar"] if include_wave else [BASE_TARGET],
        "waveMoodTargets": ["calm", "energetic", "focus"] if include_wave else [],
        "technicalEvaluationNote": (
            "Ranking metrics estimate hidden-track recovery. Wave metrics estimate mode fit and should be read separately."
        ),
    }
    return ReportPayload(
        summary=summary,
        per_user=[asdict(result) for result in per_user_results],
        per_mode=[asdict(aggregate) for aggregate in aggregates],
    )


def _make_track(track_id: int, genre: str, artist_id: int, energy: float, calm: float, focus: float) -> dict:
    return {
        "id": track_id,
        "title": f"{genre} Evaluation {track_id}",
        "artist": f"{genre} Artist {artist_id}",
        "artistId": artist_id,
        "album": f"{genre} Evaluation Album",
        "albumId": artist_id,
        "duration": "0:30",
        "durationSec": 30,
        "gradient": track_id % 12,
        "genre": genre,
        "plays": str(1000 - track_id),
        "playsCount": max(0, 1000 - track_id),
        "audioUrl": f"/media/audio/eval-{track_id}.mp3",
        "coverUrl": None,
        "trackNumber": track_id,
        "audioFeatures": {
            "calmScore": calm,
            "energeticScore": energy,
            "focusScore": focus,
        },
    }


def fixture_dataset(profiles: list[str] | None = None) -> tuple[list[dict], dict[int, dict[str, Any]], dict[int, str]]:
    genre_specs = {
        "Electro": (0.12, 0.82, 0.36),
        "Dance": (0.08, 0.88, 0.28),
        "Rock": (0.20, 0.70, 0.42),
        "Alternative": (0.36, 0.50, 0.74),
        "Classical": (0.78, 0.14, 0.68),
        "Jazz": (0.62, 0.30, 0.78),
        "R&B": (0.46, 0.52, 0.62),
        "Soul/Funk": (0.50, 0.48, 0.66),
        "Rap/Hip Hop": (0.12, 0.76, 0.32),
        "Metal": (0.04, 0.84, 0.18),
    }
    tracks: list[dict] = []
    track_id = 1
    for genre_index, (genre, (calm, energy, focus)) in enumerate(genre_specs.items(), start=1):
        for offset in range(12):
            jitter = (offset % 4) * 0.025
            tracks.append(
                _make_track(
                    track_id,
                    genre,
                    genre_index * 10 + (offset % 4),
                    min(1.0, max(0.0, energy + jitter - 0.03)),
                    min(1.0, max(0.0, calm - jitter + 0.02)),
                    min(1.0, max(0.0, focus + (0.02 if offset % 2 == 0 else -0.02))),
                )
            )
            track_id += 1

    by_genre: dict[str, list[int]] = {}
    artist_by_genre: dict[str, list[int]] = {}
    for track in tracks:
        by_genre.setdefault(track["genre"], []).append(track["id"])
        artist_by_genre.setdefault(track["genre"], []).append(track["artistId"])

    profile_defs = {
        "electro": (["Electro", "Dance"], ["Pop", "R&B"] if "Pop" in by_genre else ["R&B"]),
        "rock": (["Rock", "Alternative"], ["Metal"]),
        "calm": (["Classical", "Jazz"], ["Soul/Funk"]),
        "mixed": (["R&B", "Soul/Funk", "Alternative"], ["Rock", "Jazz"]),
        "discovery-heavy": (["Rap/Hip Hop", "Dance"], ["Classical", "Alternative"]),
    }
    selected_names = profiles or list(profile_defs)
    users: dict[int, dict[str, Any]] = {}
    labels: dict[int, str] = {}
    for index, name in enumerate(selected_names, start=1):
        primary, secondary = profile_defs[name]
        primary_ids = [track_id for genre in primary for track_id in by_genre.get(genre, [])]
        secondary_ids = [track_id for genre in secondary for track_id in by_genre.get(genre, [])]
        users[index] = {
            "likedTrackIds": primary_ids[:8],
            "historyTrackIds": primary_ids[4:14] + secondary_ids[:6],
            "playlistTrackIds": primary_ids[2:10] + secondary_ids[2:8],
            "followedArtistIds": sorted({artist_id for genre in primary for artist_id in artist_by_genre.get(genre, [])[:3]}),
        }
        labels[index] = name
    return tracks, users, labels
