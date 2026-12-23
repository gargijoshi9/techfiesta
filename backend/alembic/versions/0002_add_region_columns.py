"""Add body_part, region_source, and region_version columns to examinations

Revision ID: 0002_add_region_columns
Revises: 0001_initial_schema
Create Date: 2026-12-23
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_add_region_columns"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "examinations",
        sa.Column("body_part", sa.String(length=24), server_default="unknown", nullable=False),
    )
    op.add_column(
        "examinations",
        sa.Column("region_source", sa.String(length=32), server_default="unassigned", nullable=False),
    )
    op.add_column(
        "examinations",
        sa.Column("region_version", sa.Integer(), server_default="0", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("examinations", "region_version")
    op.drop_column("examinations", "region_source")
    op.drop_column("examinations", "body_part")
