"""accesso concesso dal titolare e verifica del cambio nome

Revision ID: 0011
Revises: 0010
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | Sequence[str] | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("employees", sa.Column("access_granted_at", sa.DateTime(timezone=True)))
    op.add_column("employees", sa.Column("name_review_from", sa.String(400)))
    # Prima di questa versione ogni attivo riceveva l'accesso alla sincronizzazione.
    op.execute("UPDATE employees SET access_granted_at = created_at WHERE status = 'ACTIVE'")


def downgrade() -> None:
    op.drop_column("employees", "name_review_from")
    op.drop_column("employees", "access_granted_at")
