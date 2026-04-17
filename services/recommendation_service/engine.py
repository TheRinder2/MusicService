from collections import Counter


def generate_recommendations(user_signals: dict, tracks: list[dict], top_n: int = 12) -> list[dict]:
    if not tracks:
        return []

    liked_ids = set(user_signals.get("likedTrackIds", []))
    history_ids = set(user_signals.get("historyTrackIds", []))
    followed_artist_ids = set(user_signals.get("followedArtistIds", []))
    playlist_track_ids = set(user_signals.get("playlistTrackIds", []))

    excluded_ids = liked_ids | history_ids
    track_by_id = {track["id"]: track for track in tracks}

    genre_counter = Counter()
    artist_counter = Counter()
    album_counter = Counter()

    for track_id in liked_ids:
        track = track_by_id.get(track_id)
        if track:
            genre_counter[track["genre"]] += 3
            artist_counter[track["artistId"]] += 3
            album_counter[track["albumId"]] += 1

    for track_id in history_ids:
        track = track_by_id.get(track_id)
        if track:
            genre_counter[track["genre"]] += 1
            artist_counter[track["artistId"]] += 1

    for track_id in playlist_track_ids:
        track = track_by_id.get(track_id)
        if track:
            genre_counter[track["genre"]] += 1

    max_plays = max((track["playsCount"] for track in tracks), default=1)
    ranked: list[dict] = []

    for track in tracks:
        if track["id"] in excluded_ids:
            continue
        score = 0.0
        reasons: list[str] = []

        genre_score = genre_counter.get(track["genre"], 0)
        artist_score = artist_counter.get(track["artistId"], 0)
        album_score = album_counter.get(track["albumId"], 0)
        popularity_score = (track["playsCount"] / max_plays) * 2.0

        if genre_score:
            score += genre_score
            reasons.append(f"Совпадает по жанру {track['genre']}")
        if artist_score:
            score += artist_score * 1.5
            reasons.append("Похож на любимых исполнителей")
        if track["artistId"] in followed_artist_ids:
            score += 4.0
            reasons.append("Исполнитель уже в ваших подписках")
        if album_score:
            score += album_score
            reasons.append("Связан с альбомами из ваших лайков")

        score += popularity_score
        if popularity_score > 1.0:
            reasons.append("Сейчас популярен у слушателей")

        if not reasons:
            reasons.append("Подходит как популярный трек")

        ranked.append({**track, "score": round(score, 2), "reasons": reasons[:3]})

    ranked.sort(key=lambda item: (-item["score"], -item["playsCount"], item["title"]))
    return ranked[:top_n]
