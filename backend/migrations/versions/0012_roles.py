"""ruoli dei dipendenti, ruoli ammessi per app, app interne (sso), permessi app in Keycloak

Revision ID: 0012
Revises: 0011
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0012"
down_revision: str | Sequence[str] | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# I ruoli del pannello app del titolare; "admin" vede sempre tutte le app.
ROLES = [
    ("admin", "Admin"),
    ("amministrazione", "Amministrazione"),
    ("marketing", "Marketing"),
    ("vendite", "Vendite"),
    ("pm-formazione", "PM Uff. Formazione"),
    ("formazione", "Uff. Formazione"),
    ("pm-adempimenti", "PM Uff. Adempimenti"),
    ("adempimenti", "Uff. Adempimenti"),
    ("esterni", "Esterni"),
]


def upgrade() -> None:
    roles = op.create_table(
        "roles",
        sa.Column("slug", sa.String(63), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
    )
    op.bulk_insert(roles, [{"slug": s, "name": n, "position": i} for i, (s, n) in enumerate(ROLES)])
    op.create_table(
        "employee_roles",
        sa.Column(
            "employee_id",
            sa.Uuid(),
            sa.ForeignKey("employees.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "role_slug",
            sa.String(63),
            sa.ForeignKey("roles.slug", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    op.create_table(
        "application_roles",
        sa.Column(
            "application_id",
            sa.Uuid(),
            sa.ForeignKey("applications.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "role_slug",
            sa.String(63),
            sa.ForeignKey("roles.slug", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    # NULL = ruolo ancora da scegliere; valorizzato e senza ruoli = "Nessun ruolo" (non invitare).
    op.add_column("employees", sa.Column("roles_chosen_at", sa.DateTime(timezone=True)))
    op.drop_constraint(op.f("ck_applications_connector"), "applications", type_="check")
    op.create_check_constraint(
        op.f("ck_applications_connector"), "applications", "connector IN ('manual', 'scim', 'sso')"
    )
    # Gruppi "app-*" chiesti a Keycloak per ogni dipendente: il worker li riallinea.
    op.create_table(
        "app_group_requests",
        sa.Column("employee_id", sa.String(100), primary_key=True),
        sa.Column("groups", postgresql.JSONB(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("app_group_requests")
    op.execute("DELETE FROM applications WHERE connector = 'sso'")
    op.drop_constraint(op.f("ck_applications_connector"), "applications", type_="check")
    op.create_check_constraint(
        op.f("ck_applications_connector"), "applications", "connector IN ('manual', 'scim')"
    )
    op.drop_column("employees", "roles_chosen_at")
    op.drop_table("application_roles")
    op.drop_table("employee_roles")
    op.drop_table("roles")
