import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LoginAttempt(Base):
    """Login OIDC in corso: lega il callback al browser che l'ha avviato."""

    __tablename__ = "login_attempts"

    state: Mapped[str] = mapped_column(String(64), primary_key=True)
    nonce: Mapped[str] = mapped_column(String(64))
    code_verifier: Mapped[str] = mapped_column(String(128))
    next_path: Mapped[str] = mapped_column(String(500))
    # Conferma con passkey per un'azione delicata (es. mostrare una chiave): Keycloak la chiede
    # anche se c'è già una sessione attiva.
    confirm: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UserSession(Base):
    """Sessione della dashboard. Il cookie contiene un token casuale; qui solo il suo SHA-256."""

    __tablename__ = "user_sessions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    subject: Mapped[str] = mapped_column(String(100), index=True)  # sub di Keycloak
    username: Mapped[str] = mapped_column(String(200))
    display_name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(320))
    roles: Mapped[list[str]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Ultima verifica di ruoli e stato su Keycloak (i ruoli non restano quelli del login).
    roles_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Quando la persona si è autenticata davvero su Keycloak (auth_time): apre per qualche
    # minuto le azioni che chiedono una conferma recente.
    authenticated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
