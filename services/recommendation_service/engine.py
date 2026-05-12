from __future__ import annotations

from dataclasses import dataclass
from math import log1p
import secrets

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

GENRE_ENERGY = {
    "classical": 0.20,
    "jazz": 0.35,
    "reggae": 0.42,
    "soul/funk": 0.50,
    "r&b": 0.52,
    "pop": 0.62,
    "alternative": 0.64,
    "rock": 0.70,
    "rap/hip hop": 0.72,
    "electro": 0.78,
    "dance": 0.86,
    "metal": 0.90,
}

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
    audio_score_ranges: dict[str, tuple[float, float]]


@dataclass(frozen=True)
class WaveModeProfile:
    target_energy: float
    mood_weight: float
    personal_weight: float
    novelty_weight: float
    popularity_weight: float
    preferred_genres: dict[str, float]
    penalized_genres: dict[str, float]
    max_artist_early: int
    max_genre_early: int
    pool_multiplier: int
    reason: str


WAVE_MODE_PROFILES = {
    "calm": WaveModeProfile(
        target_energy=0.30,
        mood_weight=9.0,
        personal_weight=2.0,
        novelty_weight=0.4,
        popularity_weight=0.2,
        preferred_genres={
            "classical": 1.00,
            "jazz": 0.92,
            "reggae": 0.82,
            "soul/funk": 0.78,
            "r&b": 0.68,
            "alternative": 0.42,
            "pop": 0.28,
        },
        penalized_genres={
            "metal": 1.20,
            "dance": 1.05,
            "electro": 0.95,
            "rap/hip hop": 0.75,
            "rock": 0.55,
        },
        max_artist_early=1,
        max_genre_early=4,
        pool_multiplier=5,
        reason="Подходит спокойной волне",
    ),
    "energetic": WaveModeProfile(
        target_energy=0.82,
        mood_weight=8.2,
        personal_weight=2.2,
        novelty_weight=0.3,
        popularity_weight=0.3,
        preferred_genres={
            "dance": 1.00,
            "electro": 0.95,
            "metal": 0.90,
            "rock": 0.82,
            "rap/hip hop": 0.78,
            "pop": 0.45,
        },
        penalized_genres={
            "classical": 1.15,
            "jazz": 0.95,
            "reggae": 0.65,
            "soul/funk": 0.55,
            "r&b": 0.42,
        },
        max_artist_early=2,
        max_genre_early=5,
        pool_multiplier=5,
        reason="Добавляет бодрый темп",
    ),
    "focus": WaveModeProfile(
        target_energy=0.52,
        mood_weight=9.2,
        personal_weight=1.2,
        novelty_weight=0.2,
        popularity_weight=0.15,
        preferred_genres={
            "alternative": 1.00,
            "r&b": 0.90,
            "jazz": 0.82,
            "soul/funk": 0.74,
            "reggae": 0.60,
            "electro": 0.12,
            "classical": 0.32,
        },
        penalized_genres={
            "metal": 1.10,
            "dance": 0.95,
            "rap/hip hop": 0.88,
            "rock": 0.45,
        },
        max_artist_early=1,
        max_genre_early=4,
        pool_multiplier=5,
        reason="Держит ровный музыкальный поток",
    ),
    "discovery": WaveModeProfile(
        target_energy=0.60,
        mood_weight=2.4,
        personal_weight=0.8,
        novelty_weight=5.5,
        popularity_weight=0.25,
        preferred_genres={},
        penalized_genres={},
        max_artist_early=1,
        max_genre_early=4,
        pool_multiplier=7,
        reason="Добавляет новое открытие",
    ),
    "familiar": WaveModeProfile(
        target_energy=0.62,
        mood_weight=1.2,
        personal_weight=8.5,
        novelty_weight=-0.3,
        popularity_weight=0.25,
        preferred_genres={},
        penalized_genres={},
        max_artist_early=2,
        max_genre_early=6,
        pool_multiplier=5,
        reason="Звучит рядом с вашими привычками",
    ),
}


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
    audio_features = _audio_features(track)
    if audio_features is not None:
        return _safe_float(audio_features.get("energeticScore"))
    genre_energy = GENRE_ENERGY.get(str(track.get("genre") or "").casefold(), 0.55)
    gradient_energy = _ratio(_safe_float(track.get("gradient")), 11.0)
    popularity = _ratio(log1p(_safe_float(track.get("playsCount"))), log1p(max_plays))
    return max(0.0, min(1.0, genre_energy * 0.45 + gradient_energy * 0.35 + popularity * 0.20))


def _audio_features(track: dict) -> dict | None:
    features = track.get("audioFeatures")
    return features if isinstance(features, dict) else None


def _audio_mode_score(mode: str, track: dict) -> float | None:
    features = _audio_features(track)
    if features is None:
        return None
    score_field = {
        "calm": "calmScore",
        "energetic": "energeticScore",
        "focus": "focusScore",
    }.get(mode)
    if score_field is None:
        return None
    return _safe_float(features.get(score_field))


def _audio_score_ranges(tracks: list[dict]) -> dict[str, tuple[float, float]]:
    ranges: dict[str, tuple[float, float]] = {}
    for field in ("calmScore", "energeticScore", "focusScore"):
        values = [
            _safe_float(features.get(field))
            for track in tracks
            if (features := _audio_features(track)) is not None and features.get(field) is not None
        ]
        if len(values) < 2:
            ranges[field] = (0.0, 1.0)
            continue
        low, high = np.percentile(np.array(values, dtype=float), [10, 90])
        if float(high - low) < 0.05:
            low, high = min(values), max(values)
        if float(high - low) < 0.05:
            low, high = 0.0, 1.0
        ranges[field] = (float(low), float(high))
    return ranges


def _normalized_audio_mode_score(mode: str, track: dict, model: RecommendationModel) -> tuple[float | None, float | None]:
    raw_score = _audio_mode_score(mode, track)
    if raw_score is None:
        return None, None
    score_field = {
        "calm": "calmScore",
        "energetic": "energeticScore",
        "focus": "focusScore",
    }[mode]
    low, high = model.audio_score_ranges.get(score_field, (0.0, 1.0))
    return raw_score, max(0.0, min(1.0, (raw_score - low) / (high - low)))


def _genre_key(track: dict) -> str:
    return str(track.get("genre") or "unknown").casefold()


def _genre_affinity(profile: WaveModeProfile, track: dict) -> float:
    genre = _genre_key(track)
    return profile.preferred_genres.get(genre, 0.0) - profile.penalized_genres.get(genre, 0.0)


def _wave_seed(seed: int | None) -> int:
    if seed is not None:
        return int(seed)
    return secrets.randbits(32)


def _mode_score_parts(
    mode: str,
    track: dict,
    model: RecommendationModel,
    similarity: float,
    excluded_ids: set[int],
) -> tuple[float, dict[str, float], list[str]]:
    profile = WAVE_MODE_PROFILES[mode]
    energy = _energy_proxy(track, model.max_plays, model.max_duration)
    popularity = _ratio(log1p(_safe_float(track.get("playsCount"))), log1p(model.max_plays))
    is_excluded = _safe_int(track.get("id")) in excluded_ids

    audio_score, normalized_audio_score = _normalized_audio_mode_score(mode, track, model)
    energy_fit = 1.0 - abs(energy - profile.target_energy)
    if normalized_audio_score is not None:
        adjusted_audio_score = normalized_audio_score
        features = _audio_features(track) or {}
        if mode == "calm":
            adjusted_audio_score -= max(0.0, _safe_float(features.get("energeticScore")) - 0.52) * 3.2
            adjusted_audio_score -= max(0.0, 0.50 - _safe_float(features.get("calmScore"))) * 1.4
        elif mode == "focus":
            adjusted_audio_score -= max(0.0, _safe_float(features.get("energeticScore")) - 0.68) * 1.8
            adjusted_audio_score -= max(0.0, _safe_float(features.get("calmScore")) - 0.78) * 0.8
        adjusted_audio_score = max(0.0, min(1.0, adjusted_audio_score))
        mood_score = max(-1.0, min(1.6, adjusted_audio_score * 1.6))
    else:
        mood_score = max(-1.0, min(1.35, energy_fit + _genre_affinity(profile, track)))
    personal_score = similarity
    novelty_score = 1.0 - similarity
    if is_excluded:
        novelty_score -= 1.0
        if mode in {"discovery", "familiar"}:
            personal_score -= 0.35

    score_parts = {
        "moodScore": round(mood_score, 4),
        "audioScore": round(audio_score, 4) if audio_score is not None else 0.0,
        "normalizedAudioScore": round(normalized_audio_score, 4) if normalized_audio_score is not None else 0.0,
        "personalScore": round(personal_score, 4),
        "noveltyScore": round(novelty_score, 4),
        "popularityScore": round(popularity, 4),
    }
    total = (
        mood_score * profile.mood_weight
        + personal_score * profile.personal_weight
        + novelty_score * profile.novelty_weight
        + popularity * profile.popularity_weight
    )

    reasons: list[str] = [profile.reason]
    if similarity > 0.55 and mode in {"familiar", "calm", "energetic", "focus"}:
        reasons.append("Учитывает ваши лайки и прослушивания")
    if audio_score is not None and mode in {"calm", "energetic", "focus"}:
        reasons.append("Подобрано по анализу звучания")
    if mode == "discovery":
        reasons.append("Уходит дальше от привычной истории")
    if popularity > 0.65:
        reasons.append("Популярно у слушателей")

    return total, score_parts, reasons


def _feature_dict(track: dict, max_plays: int, max_duration: int) -> dict[str, float]:
    genre = str(track.get("genre") or "unknown").casefold()
    artist_id = _safe_int(track.get("artistId"))
    album_id = _safe_int(track.get("albumId"))
    duration = _safe_float(track.get("durationSec"))
    plays = _safe_float(track.get("playsCount"))
    gradient = _safe_float(track.get("gradient"))
    energy = _energy_proxy(track, max_plays, max_duration)
    audio_features = _audio_features(track) or {}

    return {
        f"genre={genre}": 1.0,
        f"artist={artist_id}": 0.75,
        f"album={album_id}": 0.35,
        "duration": _ratio(duration, max_duration) * 0.10,
        "popularity": _ratio(log1p(plays), log1p(max_plays)),
        "gradient": _ratio(gradient, 11.0),
        "energy": energy,
        "calmness": 1.0 - energy,
        "audio_calm": _safe_float(audio_features.get("calmScore")),
        "audio_energetic": _safe_float(audio_features.get("energeticScore")),
        "audio_focus": _safe_float(audio_features.get("focusScore")),
    }


def _fit_clusters(matrix: np.ndarray) -> np.ndarray:
    if len(matrix) < 4:
        return np.zeros(len(matrix), dtype=int)
    cluster_count = min(8, max(2, len(matrix) // 4))
    return KMeans(n_clusters=cluster_count, n_init=10, random_state=42).fit_predict(matrix)


def build_recommendation_model(user_signals: dict, tracks: list[dict], *, with_clusters: bool = True) -> RecommendationModel | None:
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
        cluster_labels=_fit_clusters(matrix) if with_clusters else np.zeros(len(tracks), dtype=int),
        audio_score_ranges=_audio_score_ranges(tracks),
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
    score, _, reasons = _mode_score_parts(mode, track, model, similarity, excluded_ids)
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


def _weighted_wave_sample(
    ranked: list[dict],
    profile: WaveModeProfile,
    cluster_by_track_id: dict[int, int],
    limit: int,
    seed: int,
) -> list[dict]:
    if not ranked:
        return []

    rng = np.random.default_rng(seed)
    pool_size = min(len(ranked), max(limit * profile.pool_multiplier, limit + 12))
    pool = ranked[:pool_size]
    selected: list[dict] = []
    selected_ids: set[int] = set()
    artist_counts: dict[int, int] = {}
    genre_counts: dict[str, int] = {}
    cluster_counts: dict[int, int] = {}
    early_limit = max(5, limit // 2)

    while len(selected) < limit and len(selected_ids) < len(pool):
        candidates = [candidate for candidate in pool if _safe_int(candidate.get("id")) not in selected_ids]
        if not candidates:
            break

        raw_scores = np.array([float(candidate["score"]) for candidate in candidates], dtype=float)
        centered = raw_scores - float(np.max(raw_scores))
        weights = np.exp(centered / 1.35)

        for index, candidate in enumerate(candidates):
            artist_id = _safe_int(candidate.get("artistId"))
            genre = _genre_key(candidate)
            cluster_id = cluster_by_track_id.get(_safe_int(candidate.get("id")), 0)

            if len(selected) < early_limit and artist_counts.get(artist_id, 0) >= profile.max_artist_early:
                weights[index] *= 0.12
            if len(selected) < early_limit and genre_counts.get(genre, 0) >= profile.max_genre_early:
                weights[index] *= 0.18
            if len(selected) < early_limit and cluster_counts.get(cluster_id, 0) >= max(2, limit // 4):
                weights[index] *= 0.45

        if float(weights.sum()) <= 0.0:
            chosen_index = 0
        else:
            probabilities = weights / weights.sum()
            chosen_index = int(rng.choice(len(candidates), p=probabilities))

        chosen = candidates[chosen_index]
        selected.append(chosen)
        selected_ids.add(_safe_int(chosen.get("id")))
        artist_id = _safe_int(chosen.get("artistId"))
        genre = _genre_key(chosen)
        cluster_id = cluster_by_track_id.get(_safe_int(chosen.get("id")), 0)
        artist_counts[artist_id] = artist_counts.get(artist_id, 0) + 1
        genre_counts[genre] = genre_counts.get(genre, 0) + 1
        cluster_counts[cluster_id] = cluster_counts.get(cluster_id, 0) + 1

    if len(selected) < limit:
        for candidate in ranked:
            track_id = _safe_int(candidate.get("id"))
            if track_id not in selected_ids:
                selected.append(candidate)
                selected_ids.add(track_id)
            if len(selected) >= limit:
                break
    return selected


def generate_recommendations(user_signals: dict, tracks: list[dict], top_n: int = 12) -> list[dict]:
    model = build_recommendation_model(user_signals, tracks, with_clusters=False)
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


def generate_wave(user_signals: dict, tracks: list[dict], mode: str | None = None, limit: int = 30, seed: int | None = None) -> dict:
    normalized_mode = normalize_mode(mode)
    resolved_seed = _wave_seed(seed)
    model = build_recommendation_model(user_signals, tracks, with_clusters=False)
    if model is None:
        return {
            "mode": normalized_mode,
            "tracks": [],
            "modelInfo": _model_info(normalized_mode, 0, 0, 0, resolved_seed),
        }

    limit = max(1, min(limit, 60))
    profile = WAVE_MODE_PROFILES[normalized_mode]
    similarities = _similarity_scores(model)
    excluded_ids = set(user_signals.get("likedTrackIds", [])) | set(user_signals.get("historyTrackIds", []))
    genre_clusters: dict[str, int] = {}
    cluster_by_track_id: dict[int, int] = {}
    for track in model.tracks:
        genre = _genre_key(track) or "unknown"
        genre_clusters.setdefault(genre, len(genre_clusters))
        cluster_by_track_id[_safe_int(track.get("id"))] = genre_clusters[genre]
    ranked: list[dict] = []

    for index, track in enumerate(model.tracks):
        score, score_parts, reasons = _mode_score_parts(normalized_mode, track, model, float(similarities[index]), excluded_ids)
        ranked.append({**track, "score": round(score, 2), "scoreParts": score_parts, "reasons": reasons[:3]})

    ranked.sort(key=lambda item: (-item["score"], -_safe_int(item.get("playsCount")), str(item.get("title"))))
    diversified = _weighted_wave_sample(ranked, profile, cluster_by_track_id, limit, resolved_seed)
    return {
        "mode": normalized_mode,
        "tracks": diversified,
        "modelInfo": _model_info(normalized_mode, model.signal_count, len(model.tracks), len(genre_clusters), resolved_seed),
    }


def _model_info(mode: str, signal_count: int, catalogSize: int, cluster_count: int, seed: int | None = None) -> dict:
    return {
        "algorithm": "hybrid-sklearn-nearest-neighbors",
        "strategy": "mode-profile-weighted-reranking",
        "modeLabel": WAVE_MODES[mode]["label"],
        "modeDescription": WAVE_MODES[mode]["description"],
        "signalsUsed": ["likes", "history", "follows", "playlists"],
        "signalCount": signal_count,
        "catalogSize": catalogSize,
        "clusterCount": cluster_count,
        "seed": seed,
    }
