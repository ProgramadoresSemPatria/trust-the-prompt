"""Prova autenticada e certificado assinado.

Revision ID: 0001_assessments
Revises:
Create Date: 2026-12-08
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "0001_assessments"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    names = set(inspect(bind).get_table_names())
    if "assessments" not in names:
        op.create_table(
            "assessments",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("quiz_id", sa.String(length=32), nullable=False),
            sa.Column("track", sa.String(length=64), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="in_progress"),
            sa.Column("exam_token", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("final_score", sa.Numeric(5, 2), nullable=True),
            sa.Column("level", sa.String(length=32), nullable=True),
            sa.Column("competency_scores", sa.JSON(), nullable=True),
            sa.Column("session_log", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_assessments_user_id", "assessments", ["user_id"])
        op.create_index("ix_assessments_quiz_id", "assessments", ["quiz_id"], unique=True)
    if "certificates" not in names:
        op.create_table(
            "certificates",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column(
                "assessment_id",
                sa.String(length=36),
                sa.ForeignKey("assessments.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("payload", sa.JSON(), nullable=False),
            sa.Column("payload_hash", sa.String(length=64), nullable=False),
            sa.Column("signature", sa.Text(), nullable=False),
            sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_certificates_assessment_id", "certificates", ["assessment_id"], unique=True)


def downgrade() -> None:
    bind = op.get_bind()
    names = set(inspect(bind).get_table_names())
    if "certificates" in names:
        op.drop_table("certificates")
    if "assessments" in names:
        op.drop_table("assessments")
