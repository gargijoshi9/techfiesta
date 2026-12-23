"""Add reference_version column to model_predictions

Revision ID: 0003_add_reference_version
Revises: 0002_add_region_columns
Create Date: 2026-12-23
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_add_reference_version"
down_revision: Union[str, None] = "0002_add_region_columns"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "model_predictions",
        sa.Column("reference_version", sa.String(length=16), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("model_predictions", "reference_version")
