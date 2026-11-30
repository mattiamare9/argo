import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ApplicationRole(Base):
    """Ruolo ammesso su un'app (la matrice del pannello app del titolare)."""

    __tablename__ = "application_roles"

    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), primary_key=True
    )
    role_slug: Mapped[str] = mapped_column(
        ForeignKey("roles.slug", ondelete="CASCADE"), primary_key=True
    )


class Application(Base):
    """Applicazione i cui account sono gestiti da Argo (specifica §8.2)."""

    __tablename__ = "applications"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(63), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    # manual | scim | sso (app interna: si entra con il login Argo, nessun account suo)
    connector: Mapped[str] = mapped_column(String(20))
    config: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)  # solo dati non segreti
    secret_ciphertext: Mapped[str | None] = mapped_column(Text)  # cifrato con Fernet
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    role_links: Mapped[list[ApplicationRole]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )

    @property
    def roles(self) -> list[str]:
        return sorted(link.role_slug for link in self.role_links)

    __table_args__ = (
        CheckConstraint("connector IN ('manual', 'scim', 'sso')", name="connector"),
        CheckConstraint("slug ~ '^[a-z0-9-]+$'", name="slug"),
    )
