import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Servizi raggiungibili dal ponte /api/relay/<app>/<servizio>/... (relay.py).
Provider = Literal[
    "claude",
    "openai",
    "enablebanking",
    "graph",
    "cm",
    "google",
    "gemini",
    "centropaghe",
    "odoo",
    "odooweb",
    "eplan",
    "brevo",
    "dropbox",
    "unicredit",
    "stripe",
    "paypal",
]


class ApiKeyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    value: str = Field(min_length=1, max_length=10_000)
    description: str = Field(default="", max_length=1000)
    used_by: list[str] = Field(default_factory=list)
    provider: Provider | None = None
    client_id: str | None = Field(default=None, max_length=200)
    tenant_id: str | None = Field(default=None, max_length=500)  # Dropbox: il link della cartella
    mailbox: str | None = Field(default=None, max_length=200)
    code: str | None = Field(
        default=None, max_length=500
    )  # Dropbox: codice dell'autorizzazione, non salvato


class ApiKeyUpdate(BaseModel):
    """Campi assenti = invariati. `value` presente = chiave sostituita."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    value: str | None = Field(default=None, min_length=1, max_length=10_000)
    description: str | None = Field(default=None, max_length=1000)
    used_by: list[str] | None = None
    provider: Provider | None = None
    client_id: str | None = Field(default=None, max_length=200)
    tenant_id: str | None = Field(default=None, max_length=100)
    mailbox: str | None = Field(default=None, max_length=200)


class ApiKeyOut(BaseModel):
    """Il valore non esce mai qui: solo con "Mostra" (reveal) e una conferma recente."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    hint: str
    used_by: list[str]
    provider: Provider | None
    client_id: str | None
    tenant_id: str | None
    mailbox: str | None
    updated_at: datetime
    updated_by: str
