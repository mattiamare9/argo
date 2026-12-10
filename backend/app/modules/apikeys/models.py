import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)  # es. "Claude"
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    ciphertext: Mapped[str] = mapped_column(Text)  # Fernet, chiave ARGO_SECRETS_KEY
    hint: Mapped[str] = mapped_column(String(8))  # ultimi caratteri, per riconoscerla
    used_by: Mapped[list[str]] = mapped_column(JSONB, default=list)  # slug delle app
    # Servizio raggiungibile dalle app tramite il ponte (relay.py); None = solo archivio.
    provider: Mapped[str | None] = mapped_column(String(20))
    # Enable Banking e Microsoft Graph: ID dell'applicazione registrata presso il servizio.
    client_id: Mapped[str | None] = mapped_column(String(200))
    # Graph: tenant; Odoo e Eduplanweb: indirizzo https (Odoo, token Eduplanweb).
    tenant_id: Mapped[str | None] = mapped_column(String(100))
    # Microsoft Graph: l'unica casella che le app possono toccare (il ponte rifiuta le altre).
    mailbox: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by: Mapped[str] = mapped_column(String(200))
