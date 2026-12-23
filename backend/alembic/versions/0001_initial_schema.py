"""Initial VIGIL PostgreSQL / SQLite schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-23
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "examinations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("case_code", sa.String(length=32), nullable=True),
        sa.Column("image_hash", sa.String(length=64), nullable=False),
        sa.Column("image_path", sa.String(length=512), nullable=False),
        sa.Column("original_filename", sa.String(length=256), nullable=False),
        sa.Column("image_format", sa.String(length=16), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("contrast_std", sa.Float(), nullable=True),
        sa.Column("quality_warnings", sa.JSON(), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("dataset_name", sa.String(length=128), nullable=True),
        sa.Column("ground_truth_label", sa.String(length=64), nullable=True),
        sa.Column("upload_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("bypass_count", sa.Integer(), nullable=False),
        sa.Column("manual_priority", sa.Boolean(), nullable=False),
        sa.Column("priority_level", sa.String(length=16), server_default="unassigned", nullable=False),
        sa.Column("priority_reason", sa.Text(), nullable=True),
        sa.Column("priority_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("emergency_acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("priority_version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("needs_manual_review", sa.Boolean(), nullable=False),
    )
    op.create_index("ix_examinations_id", "examinations", ["id"], unique=False)
    op.create_index("ix_examinations_case_code", "examinations", ["case_code"], unique=True)
    op.create_index("ix_examinations_image_hash", "examinations", ["image_hash"], unique=True)
    op.create_index("ix_examinations_upload_timestamp", "examinations", ["upload_timestamp"], unique=False)
    op.create_index("ix_examinations_review_status", "examinations", ["review_status"], unique=False)

    op.create_table(
        "model_predictions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("examination_id", sa.Integer(), sa.ForeignKey("examinations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("model_version", sa.String(length=64), nullable=False),
        sa.Column("device", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("target_finding", sa.String(length=64), nullable=False),
        sa.Column("pneumothorax_score", sa.Float(), nullable=True),
        sa.Column("pathology_scores", sa.JSON(), nullable=False),
        sa.Column("model_evidence", sa.JSON(), nullable=True),
        sa.Column("calibrated", sa.Boolean(), nullable=False),
        sa.Column("inference_latency_ms", sa.Float(), nullable=True),
        sa.Column("heatmap_path", sa.String(length=512), nullable=True),
        sa.Column("heatmap_status", sa.String(length=32), nullable=False),
        sa.Column("tta_mean_score", sa.Float(), nullable=True),
        sa.Column("tta_std_score", sa.Float(), nullable=True),
        sa.Column("tta_passes", sa.Integer(), nullable=True),
        sa.Column("stability_label", sa.String(length=32), nullable=True),
        sa.Column("shift_status", sa.String(length=48), nullable=False),
        sa.Column("shift_distance", sa.Float(), nullable=True),
        sa.Column("shift_reference_size", sa.Integer(), nullable=False),
        sa.Column("shift_threshold", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("examination_id"),
    )
    op.create_index("ix_model_predictions_id", "model_predictions", ["id"], unique=False)

    op.create_table(
        "review_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("examination_id", sa.Integer(), sa.ForeignKey("examinations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("action_type", sa.String(length=32), nullable=False),
        sa.Column("decision_reason", sa.Text(), nullable=False),
        sa.Column("displaced_case_codes", sa.JSON(), nullable=False),
        sa.Column("prior_bypass_count", sa.Integer(), nullable=False),
        sa.Column("wait_seconds", sa.Float(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_review_history_id", "review_history", ["id"], unique=False)

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("examination_id", sa.Integer(), nullable=True),
        sa.Column("case_code", sa.String(length=32), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_events_id", "audit_events", ["id"], unique=False)
    op.create_index("ix_audit_events_event_type", "audit_events", ["event_type"], unique=False)
    op.create_index("ix_audit_events_created_at", "audit_events", ["created_at"], unique=False)

    op.create_table(
        "model_metadata",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("checkpoint", sa.String(length=128), nullable=False),
        sa.Column("device", sa.String(length=32), nullable=False),
        sa.Column("loaded", sa.Boolean(), nullable=False),
        sa.Column("load_error", sa.Text(), nullable=True),
        sa.Column("pathologies", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_model_metadata_id", "model_metadata", ["id"], unique=False)


def downgrade() -> None:
    op.drop_table("model_metadata")
    op.drop_table("audit_events")
    op.drop_table("review_history")
    op.drop_table("model_predictions")
    op.drop_table("examinations")
