from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ObservedProfile:
    user_id: int
    liked_track_ids: list[int]
    history_track_ids: list[int]
    playlist_track_ids: list[int]
    followed_artist_ids: list[int]
    source: str = "live"
    label: str | None = None

    def to_signals(self) -> dict[str, list[int]]:
        return {
            "likedTrackIds": list(self.liked_track_ids),
            "historyTrackIds": list(self.history_track_ids),
            "playlistTrackIds": list(self.playlist_track_ids),
            "followedArtistIds": list(self.followed_artist_ids),
        }


@dataclass(frozen=True)
class HoldoutCase:
    user_id: int
    observed: ObservedProfile
    holdout_track_ids: list[int]
    original_signal_count: int
    source: str = "live"
    label: str | None = None


@dataclass(frozen=True)
class InsufficientDataUser:
    user_id: int
    signal_count: int
    reason: str
    source: str = "live"
    label: str | None = None


@dataclass
class EvaluationRun:
    cases: list[HoldoutCase] = field(default_factory=list)
    insufficient: list[InsufficientDataUser] = field(default_factory=list)


@dataclass(frozen=True)
class PerUserResult:
    user_id: int
    source: str
    label: str
    target: str
    precision_at_k: float
    recall_at_k: float
    hit_rate_at_k: float
    ndcg_at_k: float
    no_repeat_rate_at_k: float
    artist_diversity_at_k: float
    genre_diversity_at_k: float
    recommended_track_ids: list[int]
    holdout_track_ids: list[int]
    mode_metrics: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class AggregateResult:
    target: str
    user_count: int
    precision_at_k: float
    recall_at_k: float
    hit_rate_at_k: float
    ndcg_at_k: float
    no_repeat_rate_at_k: float
    artist_diversity_at_k: float
    genre_diversity_at_k: float
    catalog_coverage_at_k: float
    mode_metrics: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class ReportPayload:
    summary: dict
    per_user: list[dict]
    per_mode: list[dict]
