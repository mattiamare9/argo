"""Chiavi: servizio raggiungibile dal ponte delle app (e ID applicazione di Enable Banking).

Revision ID: 0014
Revises: 0013
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | Sequence[str] | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("api_keys", sa.Column("provider", sa.String(length=20), nullable=True))
    op.add_column("api_keys", sa.Column("client_id", sa.String(length=200), nullable=True))


def downgrade() -> None:
    op.drop_column("api_keys", "client_id")
    op.drop_column("api_keys", "provider")
