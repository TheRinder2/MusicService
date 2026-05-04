from alembic import op
import sqlalchemy as sa


revision = "0002_artist_portal"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "artist_applications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("artist_name", sa.String(length=180), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("artist_id", sa.Integer(), sa.ForeignKey("artists.id"), nullable=True),
        sa.Column("admin_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_artist_applications_user_id", "artist_applications", ["user_id"], unique=False)
    op.create_index("ix_artist_applications_artist_name", "artist_applications", ["artist_name"], unique=False)
    op.create_index("ix_artist_applications_status", "artist_applications", ["status"], unique=False)
    op.create_index("ix_artist_applications_artist_id", "artist_applications", ["artist_id"], unique=False)
    op.create_index("ix_artist_applications_created_at", "artist_applications", ["created_at"], unique=False)

    op.create_table(
        "artist_memberships",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("artist_id", sa.Integer(), sa.ForeignKey("artists.id"), nullable=False),
        sa.Column("role", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("user_id", "artist_id", name="uq_artist_membership_user_artist"),
    )
    op.create_index("ix_artist_memberships_user_id", "artist_memberships", ["user_id"], unique=False)
    op.create_index("ix_artist_memberships_artist_id", "artist_memberships", ["artist_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_artist_memberships_artist_id", table_name="artist_memberships")
    op.drop_index("ix_artist_memberships_user_id", table_name="artist_memberships")
    op.drop_table("artist_memberships")

    op.drop_index("ix_artist_applications_created_at", table_name="artist_applications")
    op.drop_index("ix_artist_applications_artist_id", table_name="artist_applications")
    op.drop_index("ix_artist_applications_status", table_name="artist_applications")
    op.drop_index("ix_artist_applications_artist_name", table_name="artist_applications")
    op.drop_index("ix_artist_applications_user_id", table_name="artist_applications")
    op.drop_table("artist_applications")
