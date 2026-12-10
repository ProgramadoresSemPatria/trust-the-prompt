"""Colunas reversíveis de controle de e-mail de expiração em certificates.

Revision ID: 0006_certificate_notifications
Revises: 0005_study_path
Create Date: 2026-12-10
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "0006_certificate_notifications"
down_revision: Union[str, None] = "0005_study_path"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {item["name"] for item in inspect(bind).get_columns("certificates")}
    if "notified_30d_at" not in columns:
        op.add_column("certificates", sa.Column("notified_30d_at", sa.DateTime(timezone=True), nullable=True))
    if "notified_7d_at" not in columns:
        op.add_column("certificates", sa.Column("notified_7d_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    columns = {item["name"] for item in inspect(bind).get_columns("certificates")}
    if "notified_7d_at" in columns:
        op.drop_column("certificates", "notified_7d_at")
    if "notified_30d_at" in columns:
        op.drop_column("certificates", "notified_30d_at")
