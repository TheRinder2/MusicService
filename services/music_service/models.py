from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


class Genre(Base):
    __tablename__ = "genres"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    gradient: Mapped[int] = mapped_column(Integer, default=0)

    tracks: Mapped[list["Track"]] = relationship(back_populates="genre")


class Artist(Base):
    __tablename__ = "artists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(180), unique=True, index=True)
    followers: Mapped[int] = mapped_column(Integer, default=0)
    gradient: Mapped[int] = mapped_column(Integer, default=0)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    cover_path: Mapped[str | None] = mapped_column(String(255), nullable=True)

    albums: Mapped[list["Album"]] = relationship(back_populates="artist")
    tracks: Mapped[list["Track"]] = relationship(back_populates="artist")
    applications: Mapped[list["ArtistApplication"]] = relationship(back_populates="artist")
    memberships: Mapped[list["ArtistMembership"]] = relationship(back_populates="artist")


class ArtistApplication(Base):
    __tablename__ = "artist_applications"
    __table_args__ = (
        Index(
            "uq_artist_applications_active_user",
            "user_id",
            unique=True,
            postgresql_where=text("status IN ('pending', 'approved')"),
            sqlite_where=text("status IN ('pending', 'approved')"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    artist_name: Mapped[str] = mapped_column(String(180), index=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    artist_id: Mapped[int | None] = mapped_column(ForeignKey("artists.id"), nullable=True, index=True)
    admin_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    artist: Mapped["Artist | None"] = relationship(back_populates="applications")


class ArtistMembership(Base):
    __tablename__ = "artist_memberships"
    __table_args__ = (UniqueConstraint("user_id", "artist_id", name="uq_artist_membership_user_artist"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    artist_id: Mapped[int] = mapped_column(ForeignKey("artists.id"), index=True)
    role: Mapped[str] = mapped_column(String(40), default="owner")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    artist: Mapped["Artist"] = relationship(back_populates="memberships")


class Album(Base):
    __tablename__ = "albums"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(180), index=True)
    year: Mapped[int] = mapped_column(Integer)
    gradient: Mapped[int] = mapped_column(Integer, default=0)
    cover_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    artist_id: Mapped[int] = mapped_column(ForeignKey("artists.id"), index=True)

    artist: Mapped["Artist"] = relationship(back_populates="albums")
    tracks: Mapped[list["Track"]] = relationship(back_populates="album")


class Track(Base):
    __tablename__ = "tracks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(180), index=True)
    duration_sec: Mapped[int] = mapped_column(Integer)
    plays_count: Mapped[int] = mapped_column(Integer, default=0)
    gradient: Mapped[int] = mapped_column(Integer, default=0)
    audio_path: Mapped[str] = mapped_column(String(255))
    cover_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    track_number: Mapped[int] = mapped_column(Integer, default=1)

    artist_id: Mapped[int] = mapped_column(ForeignKey("artists.id"), index=True)
    album_id: Mapped[int] = mapped_column(ForeignKey("albums.id"), index=True)
    genre_id: Mapped[int] = mapped_column(ForeignKey("genres.id"), index=True)

    artist: Mapped["Artist"] = relationship(back_populates="tracks")
    album: Mapped["Album"] = relationship(back_populates="tracks")
    genre: Mapped["Genre"] = relationship(back_populates="tracks")
    audio_features: Mapped["TrackAudioFeatures | None"] = relationship(
        back_populates="track",
        cascade="all, delete-orphan",
        uselist=False,
    )


class TrackAudioFeatures(Base):
    __tablename__ = "track_audio_features"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    track_id: Mapped[int] = mapped_column(ForeignKey("tracks.id", ondelete="CASCADE"), unique=True, index=True)
    tempo_bpm: Mapped[float] = mapped_column(Float, default=0.0)
    rms_energy: Mapped[float] = mapped_column(Float, default=0.0)
    loudness_proxy: Mapped[float] = mapped_column(Float, default=0.0)
    spectral_centroid: Mapped[float] = mapped_column(Float, default=0.0)
    spectral_bandwidth: Mapped[float] = mapped_column(Float, default=0.0)
    zero_crossing_rate: Mapped[float] = mapped_column(Float, default=0.0)
    onset_strength: Mapped[float] = mapped_column(Float, default=0.0)
    rhythm_density: Mapped[float] = mapped_column(Float, default=0.0)
    dynamic_range: Mapped[float] = mapped_column(Float, default=0.0)
    calm_score: Mapped[float] = mapped_column(Float, default=0.0)
    energetic_score: Mapped[float] = mapped_column(Float, default=0.0)
    focus_score: Mapped[float] = mapped_column(Float, default=0.0)
    analyzer_version: Mapped[str] = mapped_column(String(80), default="audio-wave-v1")
    analyzed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, index=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    track: Mapped["Track"] = relationship(back_populates="audio_features")
