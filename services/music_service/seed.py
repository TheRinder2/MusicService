from __future__ import annotations

import io
import math
import wave

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from sqlalchemy import select
from sqlalchemy.orm import Session

from config import settings
from models import Album, Artist, Genre, Track


GENRE_SEEDS = [
    ("Electronic", 0),
    ("Jazz", 5),
    ("Ambient", 7),
    ("Indie", 2),
    ("Synthwave", 6),
    ("Dream Pop", 8),
]

ARTIST_SEEDS = [
    {
        "name": "Neon Reverie",
        "followers": 2400000,
        "gradient": 0,
        "bio": "Synthwave duo blending neon nostalgia with cinematic hooks.",
    },
    {
        "name": "Solar Drift",
        "followers": 1800000,
        "gradient": 1,
        "bio": "Ambient producer focused on spacious textures and slow-burn melodies.",
    },
    {
        "name": "Echo Static",
        "followers": 3200000,
        "gradient": 2,
        "bio": "Indie project with crisp guitar lines and a polished electronic pulse.",
    },
    {
        "name": "Midnight Bloom",
        "followers": 956000,
        "gradient": 3,
        "bio": "Dream pop act known for warm vocals and moonlit arrangements.",
    },
    {
        "name": "Circuit Grove",
        "followers": 1100000,
        "gradient": 4,
        "bio": "Electronic producer building energetic grooves for late-night listening.",
    },
    {
        "name": "Velvet Noise",
        "followers": 4700000,
        "gradient": 5,
        "bio": "Modern jazz collective balancing polish, groove, and cinematic mood.",
    },
]

ALBUM_SEEDS = [
    ("Voltage Dreams", "Neon Reverie", 2024, 0),
    ("First Light", "Neon Reverie", 2023, 5),
    ("Helio", "Solar Drift", 2023, 1),
    ("Stellar", "Solar Drift", 2024, 10),
    ("White Room", "Echo Static", 2024, 2),
    ("Debug Mode", "Echo Static", 2025, 4),
    ("Lunar Phase", "Midnight Bloom", 2023, 3),
    ("Wire Garden", "Circuit Grove", 2024, 4),
    ("Monochrome", "Velvet Noise", 2022, 5),
    ("Polished", "Velvet Noise", 2024, 7),
]

TRACK_SEEDS = [
    ("Neon Cascade", "Neon Reverie", "Voltage Dreams", "Synthwave", 222, 2400000, 0, 1),
    ("Solar Wind", "Solar Drift", "Helio", "Ambient", 255, 1800000, 1, 1),
    ("Static Hours", "Echo Static", "White Room", "Indie", 238, 3100000, 2, 1),
    ("Lunar Phase", "Midnight Bloom", "Lunar Phase", "Dream Pop", 302, 956000, 3, 1),
    ("Circuit Groove", "Circuit Grove", "Wire Garden", "Electronic", 210, 1100000, 4, 1),
    ("Velvet Dark", "Velvet Noise", "Monochrome", "Jazz", 285, 4700000, 5, 1),
    ("Prism Light", "Circuit Grove", "Wire Garden", "Electronic", 202, 678000, 6, 2),
    ("Deep Current", "Solar Drift", "Stellar", "Ambient", 370, 2100000, 7, 2),
    ("Fever Dream", "Neon Reverie", "Voltage Dreams", "Synthwave", 235, 1900000, 8, 2),
    ("Analog Heart", "Echo Static", "White Room", "Indie", 268, 2700000, 9, 2),
    ("Cold Fusion", "Solar Drift", "Stellar", "Electronic", 195, 887000, 10, 1),
    ("Silk Road", "Velvet Noise", "Monochrome", "Jazz", 333, 3400000, 11, 2),
    ("Ghost Protocol", "Echo Static", "Debug Mode", "Indie", 241, 1200000, 0, 1),
    ("Aurora Line", "Solar Drift", "Helio", "Ambient", 228, 756000, 1, 2),
    ("Chrome Waves", "Circuit Grove", "Wire Garden", "Electronic", 295, 1500000, 2, 3),
    ("Ember Fall", "Midnight Bloom", "Lunar Phase", "Dream Pop", 217, 2200000, 3, 2),
    ("Syntax Error", "Echo Static", "Debug Mode", "Indie", 178, 445000, 4, 2),
    ("Neon Genesis", "Neon Reverie", "First Light", "Synthwave", 260, 5100000, 5, 1),
    ("Deep Space", "Solar Drift", "Stellar", "Ambient", 422, 1600000, 6, 3),
    ("Brass Horizon", "Velvet Noise", "Polished", "Jazz", 284, 2900000, 7, 1),
]


def ensure_seed_data(db: Session) -> None:
    existing_track = db.execute(select(Track.id).limit(1)).scalar_one_or_none()

    s3 = boto3.client(
        "s3",
        endpoint_url=settings.minio_endpoint,
        aws_access_key_id=settings.minio_access_key,
        aws_secret_access_key=settings.minio_secret_key,
        config=Config(signature_version="s3v4"),
        region_name="us-east-1",
    )

    sync_media_assets(s3)

    if existing_track is not None:
        return

    genre_map: dict[str, Genre] = {}
    for name, gradient in GENRE_SEEDS:
        genre = Genre(name=name, gradient=gradient)
        db.add(genre)
        genre_map[name] = genre

    artist_map: dict[str, Artist] = {}
    for artist_seed in ARTIST_SEEDS:
        slug = artist_seed["name"].lower().replace(" ", "-")
        cover_path = f"covers/artists/{slug}.svg"
        artist = Artist(
            name=artist_seed["name"],
            followers=artist_seed["followers"],
            gradient=artist_seed["gradient"],
            bio=artist_seed["bio"],
            cover_path=cover_path,
        )
        db.add(artist)
        artist_map[artist.name] = artist

    db.flush()

    album_map: dict[str, Album] = {}
    for title, artist_name, year, gradient in ALBUM_SEEDS:
        slug = title.lower().replace(" ", "-")
        cover_path = f"covers/albums/{slug}.svg"
        album = Album(
            title=title,
            year=year,
            gradient=gradient,
            cover_path=cover_path,
            artist_id=artist_map[artist_name].id,
        )
        db.add(album)
        album_map[title] = album

    db.flush()

    for idx, track_seed in enumerate(TRACK_SEEDS, start=1):
        title, artist_name, album_title, genre_name, duration_sec, plays_count, gradient, track_number = track_seed
        slug = title.lower().replace(" ", "-")
        audio_path = f"audio/{slug}.wav"
        cover_path = f"covers/tracks/{slug}.svg"
        track = Track(
            id=idx,
            title=title,
            duration_sec=duration_sec,
            plays_count=plays_count,
            gradient=gradient,
            audio_path=audio_path,
            cover_path=cover_path,
            track_number=track_number,
            artist_id=artist_map[artist_name].id,
            album_id=album_map[album_title].id,
            genre_id=genre_map[genre_name].id,
        )
        db.add(track)

    db.commit()


def sync_media_assets(s3) -> None:
    for artist_seed in ARTIST_SEEDS:
        slug = artist_seed["name"].lower().replace(" ", "-")
        upload_svg(
            s3,
            f"covers/artists/{slug}.svg",
            artist_seed["name"],
            artist_seed["gradient"],
        )

    for title, _artist_name, _year, gradient in ALBUM_SEEDS:
        slug = title.lower().replace(" ", "-")
        upload_svg(s3, f"covers/albums/{slug}.svg", title, gradient)

    for title, _artist_name, _album_title, _genre_name, duration_sec, _plays_count, gradient, _track_number in TRACK_SEEDS:
        slug = title.lower().replace(" ", "-")
        upload_svg(s3, f"covers/tracks/{slug}.svg", title, gradient)
        upload_wav(s3, f"audio/{slug}.wav", title, duration_sec)


def upload_svg(s3, key: str, label: str, gradient_index: int) -> None:
    colors = [
        ("#FF6B6B", "#FF8E53"),
        ("#667EEA", "#764BA2"),
        ("#0BC5EA", "#1A7A6B"),
        ("#FC5C7D", "#6A3093"),
        ("#F7971E", "#FFD200"),
        ("#2C3E50", "#4286F4"),
        ("#DA22FF", "#9733EE"),
        ("#56CCF2", "#2F80ED"),
        ("#F093FB", "#F5576C"),
        ("#4FACFE", "#00C9FF"),
        ("#E96C5A", "#C0392B"),
        ("#2ECC71", "#1ABC9C"),
    ]
    start, end = colors[gradient_index % len(colors)]
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1200">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{start}"/><stop offset="1" stop-color="{end}"/></linearGradient></defs>
<rect width="1200" height="1200" fill="url(#g)"/>
<circle cx="900" cy="300" r="220" fill="rgba(255,255,255,0.10)"/>
<circle cx="200" cy="1080" r="320" fill="rgba(0,0,0,0.12)"/>
<text x="80" y="980" fill="white" font-size="90" font-family="Arial, sans-serif">{label}</text>
</svg>"""
    s3.put_object(
        Bucket=settings.minio_bucket,
        Key=key,
        Body=svg.encode("utf-8"),
        ContentType="image/svg+xml",
    )


def upload_wav(s3, key: str, title: str, duration_sec: int) -> None:
    sample_rate = 2000
    expected_size = duration_sec * sample_rate
    if object_is_fresh_enough(s3, key, expected_size):
        return

    frames = io.BytesIO()
    title_seed = sum(ord(char) for char in title)
    note_pool = [220.0, 246.94, 261.63, 293.66, 329.63, 349.23, 392.0, 440.0]
    melody = [note_pool[(title_seed + index * 3) % len(note_pool)] for index in range(8)]
    bass = [note_pool[(title_seed + index * 2 + 1) % len(note_pool)] / 2 for index in range(4)]
    with wave.open(frames, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(1)
        wav_file.setframerate(sample_rate)
        total_samples = duration_sec * sample_rate
        buffer = bytearray()
        for sample_index in range(total_samples):
            t = sample_index / sample_rate
            melody_note = melody[int(t * 2) % len(melody)]
            bass_note = bass[int(t) % len(bass)]
            lead = math.sin(2 * math.pi * melody_note * t)
            harmony = 0.45 * math.sin(2 * math.pi * (melody_note * 1.5) * t)
            bassline = 0.35 * math.sin(2 * math.pi * bass_note * t)
            pulse = 0.18 if int(t * 2) % 2 == 0 else -0.18
            envelope = 0.65 + 0.35 * math.sin(2 * math.pi * 0.12 * t)
            value = int(127 + 46 * (lead + harmony + bassline + pulse) * envelope / 2.0)
            buffer.append(max(0, min(255, value)))
        wav_file.writeframes(bytes(buffer))
    frames.seek(0)
    s3.put_object(
        Bucket=settings.minio_bucket,
        Key=key,
        Body=frames.read(),
        ContentType="audio/wav",
    )


def object_is_fresh_enough(s3, key: str, minimum_bytes: int) -> bool:
    try:
        metadata = s3.head_object(Bucket=settings.minio_bucket, Key=key)
    except ClientError:
        return False
    return metadata.get("ContentLength", 0) >= minimum_bytes
