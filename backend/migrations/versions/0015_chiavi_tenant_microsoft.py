"""Chiavi: tenant Microsoft per Graph (token client-credentials creato dal ponte).

Revision ID: 0015
Revises: 0014
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | Sequence[str] | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("api_keys", sa.Column("tenant_id", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("api_keys", "tenant_id")
