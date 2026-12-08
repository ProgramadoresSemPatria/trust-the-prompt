"""Plano da conta e assinaturas.

Revision ID: 0004_user_plan
Revises: 0003_token_version
Create Date: 2026-12-08
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "0004_user_plan"
down_revision: Union[str, None] = "0003_token_version"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    columns = {item["name"] for item in inspector.get_columns("users")}
    if "plan" not in columns:
        op.add_column("users", sa.Column("plan", sa.String(length=32), nullable=False, server_default="free"))
    if "plan_interval" not in columns:
        op.add_column("users", sa.Column("plan_interval", sa.String(length=16), nullable=False, server_default=""))
    if "plan_renews_at" not in columns:
        op.add_column("users", sa.Column("plan_renews_at", sa.DateTime(timezone=True), nullable=True))
    tables = set(inspector.get_table_names())
    if "subscriptions" not in tables:
        op.create_table(
            "subscriptions",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("plan", sa.String(length=32), nullable=False),
            sa.Column("interval", sa.String(length=16), nullable=False),
            sa.Column("method", sa.String(length=32), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False),
            sa.Column("amount_cents", sa.Integer(), nullable=False),
            sa.Column("renews_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_subscriptions_user_id", "subscriptions", ["user_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if "subscriptions" in set(inspector.get_table_names()):
        op.drop_index("ix_subscriptions_user_id", table_name="subscriptions")
        op.drop_table("subscriptions")
    columns = {item["name"] for item in inspector.get_columns("users")}
    if "plan_renews_at" in columns:
        op.drop_column("users", "plan_renews_at")
    if "plan_interval" in columns:
        op.drop_column("users", "plan_interval")
    if "plan" in columns:
        op.drop_column("users", "plan")
