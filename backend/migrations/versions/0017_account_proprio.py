"""Dipendenti con un account già loro (es. l'amministratore creato prima di EduPLANWeb).

Revision ID: 0017
Revises: 0016
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | Sequence[str] | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("employees", sa.Column("own_account", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("employees", "own_account")
