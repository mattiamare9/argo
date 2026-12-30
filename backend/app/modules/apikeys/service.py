import re
import uuid
from datetime import UTC, datetime

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import secrets
from app.core.config import Settings
from app.modules import audit
from app.modules.apikeys.models import ApiKey
from app.modules.apikeys.schemas import ApiKeyIn, ApiKeyOut, ApiKeyUpdate

MAILBOX = re.compile(r"^[^@\s/]+@[^@\s/]+\.[^@\s/]+$")
TENANT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]{0,99}$")  # GUID o dominio: va nell'URL del login
# Odoo e token di Eduplanweb: indirizzo scelto da chi carica la chiave (solo https).
HTTPS_URL = re.compile(r"^https://[A-Za-z0-9.-]+(:[0-9]+)?(/[A-Za-z0-9._~/-]*)?$")


class KeyNotFound(LookupError):
    pass


class KeyConflict(Exception):
    """Nome già usato o cifratura non disponibile: il motivo è per l'utente."""


def _hint(value: str) -> str:
    return f"…{value[-4:]}" if len(value) >= 12 else "…"  # chiavi corte: nessun indizio


def _encrypt(settings: Settings, value: str) -> str:
    try:
        return secrets.encrypt(settings, value)
    except secrets.SecretsError as exc:
        raise KeyConflict(
            "Non posso salvare la chiave: ARGO_SECRETS_KEY non è configurata o non è valida"
        ) from exc


async def _audit(db: AsyncSession, actor: str, action: str, key: ApiKey, **details) -> None:
    await audit.record(
        db,
        actor=f"user:{actor}",
        action=action,
        outcome="success",
        target_type="api_key",
        target_id=str(key.id),
        details={"name": key.name, **details},  # mai il valore
    )


async def _flush(db: AsyncSession, name: str) -> None:
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise KeyConflict(f"Esiste già una chiave chiamata «{name}»") from exc


def _check_provider(
    provider: str | None,
    client_id: str | None,
    value: str | None,
    tenant_id: str | None = None,
    mailbox: str | None = None,
) -> None:
    """Enable Banking firma ogni chiamata: servono l'ID applicazione e la chiave privata PEM.
    Microsoft Graph: ID applicazione e tenant, il valore è il segreto client."""
    if provider == "graph" and not (client_id and tenant_id):
        raise KeyConflict("Per Microsoft Graph servono l'ID del tenant e l'ID dell'applicazione")
    if provider == "graph" and not TENANT.match(tenant_id or ""):
        raise KeyConflict("ID del tenant non valido: è un codice come 1a2b3c4d-… o un dominio")
    # Con i permessi "Applicazione" la chiave vale per tutte le caselle: Argo la limita a una.
    if provider == "graph" and not MAILBOX.match(mailbox or ""):
        raise KeyConflict("Per Microsoft Graph serve la casella a cui limitare le app")
    if provider == "unicredit" and not client_id:
        raise KeyConflict("Per UniCredit PagOnline serve il codice del terminale")
    if provider == "paypal" and not client_id:
        raise KeyConflict("Per PayPal serve il Client ID")
    if provider == "centropaghe" and not client_id:
        raise KeyConflict("Per il Centro Paghe serve l'utente API")
    if provider in ("odoo", "odooweb", "eplan") and not (
        client_id and HTTPS_URL.match(tenant_id or "")
    ):
        raise KeyConflict(
            "Per Odoo servono l'utente (email) e l'indirizzo https"
            if provider != "eplan"
            else "Per Eduplanweb servono il client ID e l'indirizzo https del token"
        )
    if provider != "enablebanking":
        return
    if not client_id:
        raise KeyConflict("Per Enable Banking serve l'ID dell'applicazione")
    if value is not None:
        from app.modules.apikeys.relay import load_private_key

        try:
            load_private_key(value)
        except ValueError as exc:
            raise KeyConflict(
                "Per Enable Banking il valore è la chiave privata (file .pem, inizia con "
                "-----BEGIN PRIVATE KEY-----)"
            ) from exc


async def _check_one_key_per_app(db: AsyncSession, key: ApiKey) -> None:
    """Il ponte usa una sola chiave per servizio e app: due candidate sarebbero una scelta muta.

    Fanno eccezione Enable Banking (un'applicazione per banca) e Graph (una chiave per casella): lì
    l'app nomina la chiave con X-Argo-Chiave, e se non lo fa il ponte risponde 400 (relay.key_for).
    """
    if key.provider in (None, "enablebanking", "graph") or not key.used_by:
        return
    with db.no_autoflush:  # un nome doppio deve arrivare a _flush, non esplodere qui
        others = await db.scalars(
            select(ApiKey).where(ApiKey.provider == key.provider, ApiKey.id != key.id)
        )
    for other in others:
        shared = sorted(set(key.used_by) & set(other.used_by))
        if shared:
            raise KeyConflict(
                f"L'app {', '.join(shared)} usa già la chiave «{other.name}» per lo stesso "
                "servizio: ogni app ne usa una sola. Toglila da lì prima."
            )


async def list_keys(db: AsyncSession) -> list[ApiKeyOut]:
    rows = await db.scalars(select(ApiKey).order_by(ApiKey.name))
    return [ApiKeyOut.model_validate(k) for k in rows]


async def create(
    db: AsyncSession,
    settings: Settings,
    data: ApiKeyIn,
    *,
    actor: str,
    http: httpx.AsyncClient | None = None,
) -> ApiKeyOut:
    client_id = (data.client_id or "").strip() or None
    tenant_id = (data.tenant_id or "").strip() or None
    mailbox = (data.mailbox or "").strip().lower() or None
    _check_provider(data.provider, client_id, data.value.strip(), tenant_id, mailbox)
    stored = data.value.strip()
    if data.provider == "dropbox":
        from app.modules.apikeys import relay

        if not (client_id and tenant_id and (data.code or "").strip() and http):
            raise KeyConflict(
                "Per Dropbox servono App key, App secret, il codice dell'autorizzazione e il "
                "link della cartella"
            )
        try:
            stored, tenant_id = await relay.dropbox_connect(
                http, client_id, stored, (data.code or "").strip(), tenant_id
            )
        except relay.RelayError as exc:
            raise KeyConflict(str(exc)) from exc
    elif len(tenant_id or "") > 100:
        raise KeyConflict("Indirizzo o tenant troppo lungo (al massimo 100 caratteri)")
    key = ApiKey(
        id=uuid.uuid4(),
        name=data.name.strip(),
        description=data.description.strip(),
        ciphertext=_encrypt(settings, stored),
        hint=_hint(data.value.strip()),
        used_by=sorted(set(data.used_by)),
        provider=data.provider,
        client_id=client_id,
        tenant_id=tenant_id,
        mailbox=mailbox,
        updated_by=actor,
    )
    await _check_one_key_per_app(db, key)
    db.add(key)
    await _flush(db, key.name)
    await db.refresh(key)
    await _audit(db, actor, "api_key.create", key)
    await db.commit()
    return ApiKeyOut.model_validate(key)


async def update(
    db: AsyncSession, settings: Settings, key_id: uuid.UUID, data: ApiKeyUpdate, *, actor: str
) -> ApiKeyOut:
    key = await db.get(ApiKey, key_id)
    if key is None:
        raise KeyNotFound(str(key_id))
    changes = data.model_dump(exclude_unset=True)
    connection = {"provider", "value", "client_id", "tenant_id"}
    if (data.provider if "provider" in changes else key.provider) == "dropbox" and connection & set(
        changes
    ):
        raise KeyConflict(
            "Dropbox va ricollegato con un codice nuovo: elimina la chiave e aggiungila di nuovo"
        )
    if any(changes.get(f, "") is None for f in ("name", "value", "description", "used_by")):
        raise KeyConflict("Nessun campo può essere vuoto")
    if data.name is not None:
        key.name = data.name.strip()
    if data.description is not None:
        key.description = data.description.strip()
    if data.used_by is not None:
        key.used_by = sorted(set(data.used_by))
    if "provider" in changes:  # None = solo archivio
        key.provider = data.provider
    if "client_id" in changes:
        key.client_id = (data.client_id or "").strip() or None
    if "tenant_id" in changes:
        key.tenant_id = (data.tenant_id or "").strip() or None
    if "mailbox" in changes:
        key.mailbox = (data.mailbox or "").strip().lower() or None
    _check_provider(
        key.provider,
        key.client_id,
        data.value.strip() if data.value else None,
        key.tenant_id,
        key.mailbox,
    )
    if data.value is not None:
        key.ciphertext = _encrypt(settings, data.value.strip())
        key.hint = _hint(data.value.strip())
    await _check_one_key_per_app(db, key)
    key.updated_at = datetime.now(UTC)
    key.updated_by = actor
    await _flush(db, key.name)
    await _audit(
        db, actor, "api_key.update", key, fields=sorted(changes), replaced="value" in changes
    )
    await db.commit()
    return ApiKeyOut.model_validate(key)


async def delete(db: AsyncSession, key_id: uuid.UUID, *, actor: str) -> None:
    key = await db.get(ApiKey, key_id)
    if key is None:
        raise KeyNotFound(str(key_id))
    await _audit(db, actor, "api_key.delete", key)
    await db.delete(key)
    await db.commit()


async def reveal(db: AsyncSession, settings: Settings, key_id: uuid.UUID, *, actor: str) -> str:
    key = await db.get(ApiKey, key_id)
    if key is None:
        raise KeyNotFound(str(key_id))
    try:
        value = secrets.decrypt(settings, key.ciphertext)
    except secrets.SecretsError as exc:
        raise KeyConflict(f"Chiave non leggibile: {exc}") from exc
    await _audit(db, actor, "api_key.reveal", key)  # ogni lettura resta nel registro
    await db.commit()
    return value
