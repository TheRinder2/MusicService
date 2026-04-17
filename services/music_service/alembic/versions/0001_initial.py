from alembic import op
import sqlalchemy as sa


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "artists",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("followers", sa.Integer(), nullable=False),
        sa.Column("gradient", sa.Integer(), nullable=False),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("cover_path", sa.String(length=255), nullable=True),
    )
    op.create_index("ix_artists_name", "artists", ["name"], unique=True)

    op.create_table(
        "genres",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("gradient", sa.Integer(), nullable=False),
    )
    op.create_index("ix_genres_name", "genres", ["name"], unique=True)

    op.create_table(
        "albums",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("gradient", sa.Integer(), nullable=False),
        sa.Column("cover_path", sa.String(length=255), nullable=True),
        sa.Column("artist_id", sa.Integer(), sa.ForeignKey("artists.id"), nullable=False),
    )

    op.create_table(
        "tracks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("duration_sec", sa.Integer(), nullable=False),
        sa.Column("plays_count", sa.Integer(), nullable=False),
        sa.Column("gradient", sa.Integer(), nullable=False),
        sa.Column("audio_path", sa.String(length=255), nullable=False),
        sa.Column("cover_path", sa.String(length=255), nullable=True),
        sa.Column("track_number", sa.Integer(), nullable=False),
        sa.Column("artist_id", sa.Integer(), sa.ForeignKey("artists.id"), nullable=False),
        sa.Column("album_id", sa.Integer(), sa.ForeignKey("albums.id"), nullable=False),
        sa.Column("genre_id", sa.Integer(), sa.ForeignKey("genres.id"), nullable=False),
    )
    op.create_index("ix_tracks_title", "tracks", ["title"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_tracks_title", table_name="tracks")
    op.drop_table("tracks")
    op.drop_table("albums")
    op.drop_index("ix_genres_name", table_name="genres")
    op.drop_table("genres")
    op.drop_index("ix_artists_name", table_name="artists")
    op.drop_table("artists")
