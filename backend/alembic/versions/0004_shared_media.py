"""Transactional binary media storage; preserves existing records and paths."""
from alembic import op
import sqlalchemy as sa

revision = "0004_shared_media"
down_revision = "0003_add_reference_version"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "stored_media",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("examination_id", sa.Integer(), sa.ForeignKey("examinations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("content_type", sa.String(32), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("byte_count", sa.Integer(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('image', 'heatmap')", name="ck_stored_media_kind"),
        sa.CheckConstraint("byte_count > 0", name="ck_stored_media_size"),
    )
    op.create_index("ix_stored_media_examination_id", "stored_media", ["examination_id"])


def downgrade():
    # Dropping media would destroy original scans and make stored pointers invalid.
    raise RuntimeError("Shared media downgrade is destructive; restore a verified database backup instead.")
