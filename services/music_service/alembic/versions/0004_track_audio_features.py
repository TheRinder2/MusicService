"""add track audio features

Revision ID: 0004_track_audio_features
Revises: 0003_artist_app_active_unique
Create Date: 2026-05-11 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0004_track_audio_features"
down_revision: Union[str, None] = "0003_artist_app_active_unique"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "track_audio_features",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("track_id", sa.Integer(), nullable=False),
        sa.Column("tempo_bpm", sa.Float(), nullable=False, server_default="0"),
        sa.Column("rms_energy", sa.Float(), nullable=False, server_default="0"),
        sa.Column("loudness_proxy", sa.Float(), nullable=False, server_default="0"),
        sa.Column("spectral_centroid", sa.Float(), nullable=False, server_default="0"),
        sa.Column("spectral_bandwidth", sa.Float(), nullable=False, server_default="0"),
        sa.Column("zero_crossing_rate", sa.Float(), nullable=False, server_default="0"),
        sa.Column("onset_strength", sa.Float(), nullable=False, server_default="0"),
        sa.Column("rhythm_density", sa.Float(), nullable=False, server_default="0"),
        sa.Column("dynamic_range", sa.Float(), nullable=False, server_default="0"),
        sa.Column("calm_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("energetic_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("focus_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("analyzer_version", sa.String(length=80), nullable=False, server_default="audio-wave-v1"),
        sa.Column("analyzed_at", sa.DateTime(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["track_id"], ["tracks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("track_id"),
    )
    op.create_index(op.f("ix_track_audio_features_analyzed_at"), "track_audio_features", ["analyzed_at"], unique=False)
    op.create_index(op.f("ix_track_audio_features_track_id"), "track_audio_features", ["track_id"], unique=True)


def downgrade() -> None:
    op.drop_index(op.f("ix_track_audio_features_track_id"), table_name="track_audio_features")
    op.drop_index(op.f("ix_track_audio_features_analyzed_at"), table_name="track_audio_features")
    op.drop_table("track_audio_features")
