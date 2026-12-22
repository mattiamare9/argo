import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

# sso = app fatta in casa: si entra con il login Argo, i permessi seguono i ruoli.
ConnectorKind = Literal["manual", "scim", "sso"]


class ApplicationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: str = Field(pattern=r"^[a-z0-9-]+$", max_length=63)
    name: str = Field(min_length=1, max_length=200)
    connector: ConnectorKind
    config: dict[str, Any] = Field(default_factory=dict)
    secret: str | None = Field(default=None, min_length=1)
    enabled: bool = True
    roles: list[str] = Field(default_factory=list)  # ruoli ammessi; "admin" le vede tutte


class ApplicationUpdate(BaseModel):
    """PATCH: `secret` assente = invariato, `null` = rimosso, stringa = nuovo valore."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    config: dict[str, Any] | None = None
    enabled: bool | None = None
    secret: str | None = Field(default=None, min_length=1)
    roles: list[str] | None = None


class ApplicationOut(BaseModel):
    """Il segreto non esce mai: solo `has_secret`."""

    id: uuid.UUID
    slug: str
    name: str
    connector: ConnectorKind
    config: dict[str, Any]
    domain: str | None  # nome completo dell'app interna, anche se non ancora pubblicata
    has_secret: bool
    enabled: bool
    roles: list[str]
    created_at: datetime
    updated_at: datetime


class PortalApp(BaseModel):
    slug: str
    name: str
    url: str | None  # None: indirizzo non ancora impostato in Argo
    # Stessa app anche come APK Android (stesso permesso, dati separati sul telefono).
    apk_url: str | None = None
    # Servizio sempre acceso sulla VPS (config "servizio"): nel portale un pallino.
    sempre_attiva: bool = False


class Portal(BaseModel):
    """Il quadro delle app di app.safetia.it: solo quelle che la persona può aprire."""

    name: str
    email: str | None
    apps: list[PortalApp]


class SiteRelease(BaseModel):
    id: str
    published_at: datetime
    published_by: str
    filename: str
    size: int
    files: int
    sha256: str


class SiteOut(BaseModel):
    """Pubblicazione di un'app interna statica (modulo site.py)."""

    configured: bool  # False: questa installazione non ha la cartella delle app
    source: Literal["none", "argo", "external"]
    current: SiteRelease | None
    previous: SiteRelease | None
