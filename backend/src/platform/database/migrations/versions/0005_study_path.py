"""Catálogo de conteúdo e trilha de estudos.

Revision ID: 0005_study_path
Revises: 0004_user_plan
Create Date: 2026-12-08
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "0005_study_path"
down_revision: Union[str, None] = "0004_user_plan"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    names = set(inspect(bind).get_table_names())
    if "content_items" not in names:
        op.create_table(
            "content_items",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("slug", sa.String(length=80), nullable=False),
            sa.Column("theme", sa.String(length=80), nullable=False),
            sa.Column("kind", sa.String(length=32), nullable=False),
            sa.Column("level", sa.String(length=24), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("duration_min", sa.Integer(), nullable=False),
            sa.Column("extra", sa.JSON(), nullable=True),
        )
        op.create_index("ix_content_items_slug", "content_items", ["slug"], unique=True)
        op.create_index("ix_content_items_theme", "content_items", ["theme"])
    if "study_trails" not in names:
        op.create_table(
            "study_trails",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("assessment_id", sa.String(length=36), sa.ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False),
            sa.Column("version", sa.Integer(), nullable=False),
            sa.Column("weekly_hours", sa.Integer(), nullable=False),
            sa.Column("payload", sa.JSON(), nullable=False),
        )
        op.create_index("ix_study_trails_user_id", "study_trails", ["user_id"])
        op.create_index("ix_study_trails_assessment_id", "study_trails", ["assessment_id"])
    if "study_trail_versions" not in names:
        op.create_table(
            "study_trail_versions",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("trail_id", sa.String(length=36), sa.ForeignKey("study_trails.id", ondelete="CASCADE"), nullable=False),
            sa.Column("version", sa.Integer(), nullable=False),
            sa.Column("assessment_id", sa.String(length=36), nullable=False),
            sa.Column("payload", sa.JSON(), nullable=False),
        )
        op.create_index("ix_study_trail_versions_trail_id", "study_trail_versions", ["trail_id"])
    if "study_step_progress" not in names:
        op.create_table(
            "study_step_progress",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("trail_id", sa.String(length=36), sa.ForeignKey("study_trails.id", ondelete="CASCADE"), nullable=False),
            sa.Column("step_id", sa.String(length=80), nullable=False),
            sa.Column("status", sa.String(length=24), nullable=False),
            sa.Column("score", sa.Float(), nullable=True),
            sa.Column("attempts", sa.Integer(), nullable=False),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_study_step_progress_trail_id", "study_step_progress", ["trail_id"])
    if "study_reviews" not in names:
        op.create_table(
            "study_reviews",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("trail_id", sa.String(length=36), sa.ForeignKey("study_trails.id", ondelete="CASCADE"), nullable=False),
            sa.Column("resource_slug", sa.String(length=80), nullable=False),
            sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("interval_day", sa.Integer(), nullable=False),
            sa.Column("done_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_study_reviews_trail_id", "study_reviews", ["trail_id"])
    if "catalog_gaps" not in names:
        op.create_table(
            "catalog_gaps",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("theme", sa.String(length=80), nullable=False),
            sa.Column("note", sa.Text(), nullable=False),
            sa.Column("trail_id", sa.String(length=36), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    names = set(inspect(bind).get_table_names())
    for table in ("catalog_gaps", "study_reviews", "study_step_progress", "study_trail_versions", "study_trails", "content_items"):
        if table in names:
            op.drop_table(table)
