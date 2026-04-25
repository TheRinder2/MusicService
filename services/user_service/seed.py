from sqlalchemy import select
from sqlalchemy.orm import Session

from config import settings
from models import FollowedArtist, HistoryItem, Interaction, LikedTrack, Playlist, PlaylistTrack, User
from security import hash_password


# Demo content is created only for an empty database so local environments remain usable out of the box.
def ensure_seed_data(db: Session) -> None:
    existing = db.execute(select(User.id).limit(1)).scalar_one_or_none()
    if existing is not None:
        return

    demo_user = User(
        username="demo",
        email=settings.demo_email,
        display_name="User",
        password_hash=hash_password(settings.demo_password),
        joined_year=2024,
    )
    second_user = User(
        username="listener",
        email="listener@beatquest.local",
        display_name="Listener",
        password_hash=hash_password("listener123"),
        joined_year=2025,
    )
    db.add_all([demo_user, second_user])
    db.flush()

    for track_id in [1, 3, 6, 12]:
        db.add(LikedTrack(user_id=demo_user.id, track_id=track_id))
        db.add(Interaction(user_id=demo_user.id, track_id=track_id, interaction_type="like", weight=5))

    history_track_ids = [1, 9, 3, 18, 6, 2, 10]
    for position, track_id in enumerate(history_track_ids):
        db.add(HistoryItem(user_id=demo_user.id, track_id=track_id))
        db.add(Interaction(user_id=demo_user.id, track_id=track_id, interaction_type="play", weight=max(1, 5 - position // 2)))

    for artist_id in [1, 3]:
        db.add(FollowedArtist(user_id=demo_user.id, artist_id=artist_id))

    playlist_seeds = [
        ("Late Night Drive", "Для пустых шоссе и ясного неба", 0, [1, 9, 18, 15]),
        ("Focus Mode", "Глубокая концентрация", 1, [2, 8, 10, 14]),
        ("Sunday Morning", "Медленно, тепло, легко", 2, [6, 12, 20]),
    ]
    for name, description, gradient, track_ids in playlist_seeds:
        playlist = Playlist(user_id=demo_user.id, name=name, description=description, gradient=gradient)
        db.add(playlist)
        db.flush()
        for position, track_id in enumerate(track_ids, start=1):
            db.add(PlaylistTrack(playlist_id=playlist.id, track_id=track_id, position=position))

    db.commit()
