"""Cartão público do candidato.

Revision ID: 0002_profiles
Revises: 0001_assessments
Create Date: 2026-12-08
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "0002_profiles"
down_revision: Union[str, None] = "0001_assessments"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    names = set(inspect(bind).get_table_names())
    if "profiles" in names:
        return
    op.create_table(
        "profiles",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("headline", sa.Text(), nullable=False, server_default=""),
        sa.Column("github", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("linkedin", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("contact_email", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("show_contact", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("avatar_path", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("cv_path", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_profiles_user_id", "profiles", ["user_id"], unique=True)
    op.create_index("ix_profiles_slug", "profiles", ["slug"], unique=True)


def downgrade() -> None:
    bind = op.get_bind()
    names = set(inspect(bind).get_table_names())
    if "profiles" in names:
        op.drop_table("profiles")
