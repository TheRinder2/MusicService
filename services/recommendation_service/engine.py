from __future__ import annotations

from dataclasses import dataclass
from math import log1p

import numpy as np
from sklearn.cluster import KMeans
from sklearn.feature_extraction import DictVectorizer
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import normalize


WAVE_MODES = {
    "calm": {
        "label": "Спокойная",
        "description": "Мягкая очередь с меньшей энергией и близкими жанрами.",
    },
    "energetic": {
        "label": "Бодрая",
        "description": "Более динамичные и популярные треки с заметным движением.",
    },
    "focus": {
        "label": "Фокус",
        "description": "Ровный поток без резких скачков между жанрами и артистами.",
    },
    "discovery": {
        "label": "Открытия",
        "description": "Больше новых артистов и треков вне привычной истории.",
    },
    "familiar": {
        "label": "Знакомое рядом",
        "description": "Максимально близко к лайкам, подпискам и плейлистам.",
    },
}

DEFAULT_WAVE_MODE = "familiar"


@dataclass
class RecommendationModel:
    tracks: list[dict]
    matrix: np.ndarray
    vectorizer: DictVectorizer
    user_vector: np.ndarray | None
    signal_count: int
    max_plays: int
    max_duration: int
    cluster_labels: np.ndarray


def normalize_mode(mode: str | None) -> str:
    normalized = (mode or DEFAULT_WAVE_MODE).strip().lower()
    return normalized if normalized in WAVE_MODES else DEFAULT_WAVE_MODE


def _safe_int(value: object, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _safe_float(value: object, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _ratio(value: float, maximum: float) -> float:
    if maximum <= 0:
        return 0.0
    return max(0.0, min(1.0, value / maximum))


def _energy_proxy(track: dict, max_plays: int, max_duration: int) -> float:
    gradient_energy = _ratio(_safe_float(track.get("gradient")), 11.0)
    popularity = _ratio(log1p(_safe_float(track.get("playsCount"))), log1p(max_plays))
    shortness = 1.0 - _ratio(_safe_float(track.get("durationSec")), max_duration)
    return max(0.0, min(1.0, gradient_energy * 0.45 + popularity * 0.30 + shortness * 0.25))


def _feature_dict(track: dict, max_plays: int, max_duration: int) -> dict[str, float]:
    genre = str(track.get("genre") or "unknown").casefold()
    artist_id = _safe_int(track.get("artistId"))
    album_id = _safe_int(track.get("albumId"))
    duration = _safe_float(track.get("durationSec"))
    plays = _safe_float(track.get("playsCount"))
    gradient = _safe_float(track.get("gradient"))
    energy = _energy_proxy(track, max_plays, max_duration)

    return {
        f"genre={genre}": 1.0,
        f"artist={artist_id}": 0.75,
        f"album={album_id}": 0.35,
        "duration": _ratio(duration, max_duration),
        "popularity": _ratio(log1p(plays), log1p(max_plays)),
        "gradient": _ratio(gradient, 11.0),
        "energy": energy,
        "calmness": 1.0 - energy,
    }


def _fit_clusters(matrix: np.ndarray) -> np.ndarray:
    if len(matrix) < 4:
        return np.zeros(len(matrix), dtype=int)
    cluster_count = min(8, max(2, len(matrix) // 4))
    return KMeans(n_clusters=cluster_count, n_init=10, random_state=42).fit_predict(matrix)


def build_recommendation_model(user_signals: dict, tracks: list[dict]) -> RecommendationModel | None:
    if not tracks:
        return None

    max_plays = max((_safe_int(track.get("playsCount"), 0) for track in tracks), default=1) or 1
    max_duration = max((_safe_int(track.get("durationSec"), 0) for track in tracks), default=1) or 1
    feature_rows = [_feature_dict(track, max_plays, max_duration) for track in tracks]
    vectorizer = DictVectorizer(sparse=False)
    matrix = normalize(vectorizer.fit_transform(feature_rows), norm="l2")

    track_index = {_safe_int(track.get("id")): index for index, track in enumerate(tracks)}
    followed_artist_ids = set(user_signals.get("followedArtistIds", []))
    weighted_vectors: list[np.ndarray] = []
    signal_count = 0

    def add_track_vector(track_id: int, weight: float) -> None:
        nonlocal signal_count
        index = track_index.get(_safe_int(track_id))
        if index is None:
            return
        weighted_vectors.append(matrix[index] * weight)
        signal_count += 1

    for track_id in user_signals.get("likedTrackIds", []):
        add_track_vector(track_id, 5.0)
    for position, track_id in enumerate(user_signals.get("historyTrackIds", [])):
        add_track_vector(track_id, max(1.0, 3.0 - position * 0.08))
    for track_id in user_signals.get("playlistTrackIds", []):
        add_track_vector(track_id, 2.0)

    if followed_artist_ids:
        for index, track in enumerate(tracks):
            if _safe_int(track.get("artistId")) in followed_artist_ids:
                weighted_vectors.append(matrix[index] * 1.75)
                signal_count += 1

    user_vector = None
    if weighted_vectors:
        user_vector = normalize(np.sum(weighted_vectors, axis=0, keepdims=True), norm="l2")[0]

    return RecommendationModel(
        tracks=tracks,
        matrix=matrix,
        vectorizer=vectorizer,
        user_vector=user_vector,
        signal_count=signal_count,
        max_plays=max_plays,
        max_duration=max_duration,
        cluster_labels=_fit_clusters(matrix),
    )


def _similarity_scores(model: RecommendationModel) -> np.ndarray:
    if model.user_vector is None:
        return np.zeros(len(model.tracks))
    neighbor_count = min(len(model.tracks), max(1, len(model.tracks)))
    neighbors = NearestNeighbors(n_neighbors=neighbor_count, metric="cosine")
    neighbors.fit(model.matrix)
    distances, indices = neighbors.kneighbors(model.user_vector.reshape(1, -1), n_neighbors=neighbor_count)
    scores = np.zeros(len(model.tracks))
    for distance, index in zip(distances[0], indices[0]):
        scores[index] = max(0.0, 1.0 - float(distance))
    return scores


def _mode_score(mode: str, track: dict, model: RecommendationModel, similarity: float, excluded_ids: set[int]) -> tuple[float, list[str]]:
    energy = _energy_proxy(track, model.max_plays, model.max_duration)
    popularity = _ratio(log1p(_safe_float(track.get("playsCount"))), log1p(model.max_plays))
    duration = _ratio(_safe_float(track.get("durationSec")), model.max_duration)
    is_excluded = _safe_int(track.get("id")) in excluded_ids
    score = similarity * 8.0 + popularity * 2.0
    reasons: list[str] = []

    if similarity > 0.55:
        reasons.append("Близко к вашим лайкам и прослушиваниям")
    if popularity > 0.65:
        reasons.append("Популярно у слушателей")

    if mode == "calm":
        score += (1.0 - energy) * 4.0
        score -= max(0.0, energy - 0.62) * 3.0
        reasons.append("Подходит спокойной волне")
    elif mode == "energetic":
        score += energy * 4.0 + (1.0 - duration) * 1.2
        reasons.append("Добавляет бодрый темп")
    elif mode == "focus":
        score += (1.0 - abs(energy - 0.45)) * 3.0 + similarity * 1.5
        reasons.append("Держит ровный музыкальный поток")
    elif mode == "discovery":
        score += (1.0 - similarity) * 2.2
        if is_excluded:
            score -= 7.0
        reasons.append("Добавляет новое открытие")
    elif mode == "familiar":
        score += similarity * 4.0
        if is_excluded:
            score -= 4.0
        reasons.append("Звучит рядом с вашими привычками")

    return score, reasons


def _diversify(ranked: list[dict], cluster_by_track_id: dict[int, int], limit: int) -> list[dict]:
    selected: list[dict] = []
    artist_counts: dict[int, int] = {}
    cluster_counts: dict[int, int] = {}

    for candidate in ranked:
        artist_id = _safe_int(candidate.get("artistId"))
        cluster_id = cluster_by_track_id.get(_safe_int(candidate.get("id")), 0)
        if artist_counts.get(artist_id, 0) >= 2 and len(selected) < max(6, limit // 2):
            continue
        if cluster_counts.get(cluster_id, 0) >= max(2, limit // 4) and len(selected) < max(6, limit // 2):
            continue
        selected.append(candidate)
        artist_counts[artist_id] = artist_counts.get(artist_id, 0) + 1
        cluster_counts[cluster_id] = cluster_counts.get(cluster_id, 0) + 1
        if len(selected) >= limit:
            return selected

    if len(selected) < limit:
        selected_ids = {_safe_int(track.get("id")) for track in selected}
        for candidate in ranked:
            if _safe_int(candidate.get("id")) not in selected_ids:
                selected.append(candidate)
            if len(selected) >= limit:
                break
    return selected


def generate_recommendations(user_signals: dict, tracks: list[dict], top_n: int = 12) -> list[dict]:
    model = build_recommendation_model(user_signals, tracks)
    if model is None:
        return []

    liked_ids = set(user_signals.get("likedTrackIds", []))
    history_ids = set(user_signals.get("historyTrackIds", []))
    excluded_ids = liked_ids | history_ids
    similarities = _similarity_scores(model)
    ranked: list[dict] = []

    for index, track in enumerate(model.tracks):
        track_id = _safe_int(track.get("id"))
        if track_id in excluded_ids and len(model.tracks) > top_n:
            continue
        score, reasons = _mode_score("familiar", track, model, float(similarities[index]), excluded_ids)
        if not reasons:
            reasons.append("Подходит как популярный трек")
        ranked.append({**track, "score": round(score, 2), "reasons": reasons[:3]})

    ranked.sort(key=lambda item: (-item["score"], -_safe_int(item.get("playsCount")), str(item.get("title"))))
    return ranked[:top_n]


def generate_wave(user_signals: dict, tracks: list[dict], mode: str | None = None, limit: int = 30) -> dict:
    normalized_mode = normalize_mode(mode)
    model = build_recommendation_model(user_signals, tracks)
    if model is None:
        return {
            "mode": normalized_mode,
            "tracks": [],
            "modelInfo": _model_info(normalized_mode, 0, 0, 0),
        }

    limit = max(1, min(limit, 60))
    similarities = _similarity_scores(model)
    excluded_ids = set(user_signals.get("likedTrackIds", [])) | set(user_signals.get("historyTrackIds", []))
    cluster_by_track_id = {
        _safe_int(track.get("id")): int(model.cluster_labels[index])
        for index, track in enumerate(model.tracks)
    }
    ranked: list[dict] = []

    for index, track in enumerate(model.tracks):
        score, reasons = _mode_score(normalized_mode, track, model, float(similarities[index]), excluded_ids)
        ranked.append({**track, "score": round(score, 2), "reasons": reasons[:3]})

    ranked.sort(key=lambda item: (-item["score"], -_safe_int(item.get("playsCount")), str(item.get("title"))))
    diversified = _diversify(ranked, cluster_by_track_id, limit)
    return {
        "mode": normalized_mode,
        "tracks": diversified,
        "modelInfo": _model_info(normalized_mode, model.signal_count, len(model.tracks), len(set(model.cluster_labels))),
    }


def _model_info(mode: str, signal_count: int, catalogSize: int, cluster_count: int) -> dict:
    return {
        "algorithm": "hybrid-sklearn-nearest-neighbors",
        "modeLabel": WAVE_MODES[mode]["label"],
        "modeDescription": WAVE_MODES[mode]["description"],
        "signalsUsed": ["likes", "history", "follows", "playlists"],
        "signalCount": signal_count,
        "catalogSize": catalogSize,
        "clusterCount": cluster_count,
    }
