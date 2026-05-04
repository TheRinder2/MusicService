"""Add active artist application uniqueness."""

from alembic import op
import sqlalchemy as sa


revision = "0003_artist_application_active_unique"
down_revision = "0002_artist_portal"
branch_labels = None
depends_on = None


ACTIVE_APPLICATION_WHERE = sa.text("status IN ('pending', 'approved')")


def upgrade() -> None:
    op.create_index(
        "uq_artist_applications_active_user",
        "artist_applications",
        ["user_id"],
        unique=True,
        postgresql_where=ACTIVE_APPLICATION_WHERE,
        sqlite_where=ACTIVE_APPLICATION_WHERE,
    )


def downgrade() -> None:
    op.drop_index("uq_artist_applications_active_user", table_name="artist_applications")
