"""Colunas de verificação de identidade (KYC / Didit) em users.

Revision ID: 0007_user_kyc
Revises: 0006_certificate_notifications
Create Date: 2026-12-10
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "0007_user_kyc"
down_revision: Union[str, None] = "0006_certificate_notifications"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {item["name"] for item in inspect(bind).get_columns("users")}
    if "kyc_status" not in columns:
        op.add_column("users", sa.Column("kyc_status", sa.String(length=24), nullable=False, server_default="unverified"))
    if "kyc_session_id" not in columns:
        op.add_column("users", sa.Column("kyc_session_id", sa.String(length=128), nullable=False, server_default=""))
    if "kyc_verified_at" not in columns:
        op.add_column("users", sa.Column("kyc_verified_at", sa.DateTime(timezone=True), nullable=True))
    if "kyc_commitment" not in columns:
        op.add_column("users", sa.Column("kyc_commitment", sa.String(length=128), nullable=False, server_default=""))


def downgrade() -> None:
    bind = op.get_bind()
    columns = {item["name"] for item in inspect(bind).get_columns("users")}
    for name in ("kyc_commitment", "kyc_verified_at", "kyc_session_id", "kyc_status"):
        if name in columns:
            op.drop_column("users", name)
