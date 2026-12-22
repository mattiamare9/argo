import asyncio
import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import secrets
from app.core.config import Settings
from app.modules import audit
from app.modules.applications import repository, site
from app.modules.applications.models import Application, ApplicationRole
from app.modules.applications.schemas import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationUpdate,
    SiteOut,
)


class ApplicationNotFound(LookupError):
    pass


class ApplicationConflict(Exception):
    """Operazione non eseguibile nello stato attuale (slug in uso, chiave segreti assente)."""


class InvalidApplication(ValueError):
    """Configurazione incoerente con il connettore."""


# Chiavi di config ammesse per connettore (solo dati non segreti).
# servizio (sso): l'app ha un servizio sempre acceso sulla VPS; la pagina lo segna con un'icona.
CONFIG_KEYS = {
    "manual": {"notes"},
    "scim": {"base_url"},
    "sso": {"url", "notes", "apk_url", "servizio"},
}


def validate_config(connector: str, config: dict[str, Any]) -> None:
    unknown = set(config) - CONFIG_KEYS[connector]
    if unknown:
        raise InvalidApplication(
            f"Campi di configurazione non ammessi: {', '.join(sorted(unknown))}"
        )
    if not all(isinstance(v, str) for v in config.values()):
        raise InvalidApplication("I valori di configurazione devono essere testo")
    if connector == "scim" and not config.get("base_url", "").startswith(("http://", "https://")):
        raise InvalidApplication("Per SCIM serve base_url, un indirizzo http(s)")


def _domain(settings: Settings, app: Application) -> str | None:
    if app.connector != "sso":
        return None
    if url := app.config.get("url"):
        return urlsplit(url).hostname
    return f"{app.slug}.{settings.apps_parent_domain}" if settings.apps_parent_domain else None


def to_out(settings: Settings, app: Application) -> ApplicationOut:
    return ApplicationOut(
        id=app.id,
        slug=app.slug,
        name=app.name,
        connector=app.connector,
        config=app.config,
        domain=_domain(settings, app),
        has_secret=app.secret_ciphertext is not None,
        enabled=app.enabled,
        roles=app.roles,
        created_at=app.created_at,
        updated_at=app.updated_at,
    )


def _encrypt(settings: Settings, plaintext: str) -> str:
    try:
        return secrets.encrypt(settings, plaintext)
    except secrets.SecretsError as exc:
        raise ApplicationConflict(
            "Non posso salvare il segreto: la chiave di cifratura (ARGO_SECRETS_KEY) "
            "non è configurata o non è valida"
        ) from exc


def _check_secret_allowed(connector: str, secret: str | None) -> None:
    if secret is not None and connector in ("manual", "sso"):
        raise InvalidApplication("Questo tipo di applicazione non usa segreti")


def _set_roles(app: Application, roles: list[str]) -> None:
    wanted = set(roles)
    # Tiene i legami già presenti: ricrearli violerebbe la chiave primaria al flush.
    app.role_links = [link for link in app.role_links if link.role_slug in wanted] + [
        ApplicationRole(role_slug=slug) for slug in sorted(wanted - set(app.roles))
    ]


async def _flush_roles(db: AsyncSession) -> None:
    try:
        await db.flush()
    except IntegrityError as exc:  # chiave esterna su roles.slug
        await db.rollback()
        raise InvalidApplication("Ruolo sconosciuto") from exc


async def _audit(
    db: AsyncSession, actor: str, action: str, app: Application, details: dict
) -> None:
    await audit.record(
        db,
        actor=f"user:{actor}",
        action=action,
        outcome="success",
        target_type="application",
        target_id=str(app.id),
        details={"slug": app.slug, **details},  # mai il segreto
    )


async def list_applications(db: AsyncSession, settings: Settings) -> list[ApplicationOut]:
    return [to_out(settings, a) for a in await repository.list_all(db)]


async def get_application(db: AsyncSession, application_id: uuid.UUID) -> Application | None:
    return await repository.get(db, application_id)


async def list_enabled(db: AsyncSession) -> list[Application]:
    return await repository.list_all(db, only_enabled=True)


async def create(
    db: AsyncSession, settings: Settings, data: ApplicationCreate, *, actor: str
) -> ApplicationOut:
    validate_config(data.connector, data.config)
    _check_secret_allowed(data.connector, data.secret)
    if await repository.get_by_slug(db, data.slug):
        raise ApplicationConflict(f"Esiste già un'applicazione con slug «{data.slug}»")
    app = Application(
        slug=data.slug,
        name=data.name,
        connector=data.connector,
        config=data.config,
        enabled=data.enabled,
        secret_ciphertext=_encrypt(settings, data.secret) if data.secret else None,
        role_links=[ApplicationRole(role_slug=slug) for slug in sorted(set(data.roles))],
    )
    db.add(app)
    try:
        await db.flush()
    except IntegrityError as exc:  # slug concorrente o ruolo sconosciuto
        await db.rollback()
        if await repository.get_by_slug(db, data.slug):
            raise ApplicationConflict(f"Esiste già un'applicazione con slug «{data.slug}»") from exc
        raise InvalidApplication("Ruolo sconosciuto") from exc
    await db.refresh(app)
    await _audit(
        db,
        actor,
        "application.create",
        app,
        {
            "connector": app.connector,
            "name": app.name,
            "has_secret": data.secret is not None,
            "roles": app.roles,
        },
    )
    await db.commit()
    return to_out(settings, app)


async def update(
    db: AsyncSession,
    settings: Settings,
    application_id: uuid.UUID,
    data: ApplicationUpdate,
    *,
    actor: str,
) -> ApplicationOut:
    app = await repository.get(db, application_id)
    if app is None:
        raise ApplicationNotFound(str(application_id))
    changes = data.model_dump(exclude_unset=True)
    if any(field in changes and changes[field] is None for field in ("name", "enabled", "roles")):
        raise InvalidApplication("name, enabled e roles non possono essere null")
    if data.config is not None:
        validate_config(app.connector, data.config)
        # Il token non deve partire verso un indirizzo diverso da quello per cui è stato dato.
        if data.config.get("base_url") != app.config.get("base_url") and "secret" not in changes:
            app.secret_ciphertext = None
    if "secret" in changes:
        _check_secret_allowed(app.connector, data.secret)
        app.secret_ciphertext = _encrypt(settings, data.secret) if data.secret else None
    for field in ("name", "config", "enabled"):
        if changes.get(field) is not None:
            setattr(app, field, changes[field])
    details: dict[str, Any] = {"fields": sorted(k for k in changes if k != "secret")}
    if data.roles is not None:
        details["roles"] = {"before": app.roles, "after": sorted(set(data.roles))}
        _set_roles(app, data.roles)
        await _flush_roles(db)
    app.updated_at = datetime.now(UTC)
    if "secret" in changes:
        details["secret"] = "set" if data.secret else "cleared"
    await _audit(db, actor, "application.update", app, details)
    await db.commit()
    return to_out(settings, app)


async def delete(db: AsyncSession, application_id: uuid.UUID, *, actor: str) -> None:
    app = await repository.get(db, application_id)
    if app is None:
        raise ApplicationNotFound(str(application_id))
    await _audit(db, actor, "application.delete", app, {"name": app.name})
    await db.delete(app)
    await db.commit()


# --- Pubblicazione delle app interne statiche (site.py) ---


class SiteUnavailable(Exception):
    """Questa installazione non ha la cartella delle app (ARGO_APPS_DIR)."""


async def _internal_app(db: AsyncSession, application_id: uuid.UUID) -> Application:
    app = await repository.get(db, application_id)
    if app is None:
        raise ApplicationNotFound(str(application_id))
    if app.connector != "sso":
        raise InvalidApplication("Si pubblicano solo le app interne")
    return app


def _site_out(settings: Settings, slug: str) -> SiteOut:
    if settings.apps_dir is None:
        return SiteOut(configured=False, source="none", current=None, previous=None)
    found = site.status(settings.apps_dir, slug)
    return SiteOut(
        configured=True,
        source=found.source,
        current=asdict(found.current) if found.current else None,
        previous=asdict(found.previous) if found.previous else None,
    )


async def site_status(db: AsyncSession, settings: Settings, application_id: uuid.UUID) -> SiteOut:
    app = await _internal_app(db, application_id)
    return _site_out(settings, app.slug)


async def publish_site(
    db: AsyncSession,
    settings: Settings,
    application_id: uuid.UUID,
    upload: Path,
    filename: str,
    *,
    actor: str,
) -> SiteOut:
    app = await _internal_app(db, application_id)
    if settings.apps_dir is None:
        raise SiteUnavailable()
    release = await asyncio.to_thread(
        site.publish, settings.apps_dir, app.slug, upload, filename, actor=actor
    )
    # Prima pubblicazione: l'indirizzo del portale è quello che il proxy serve.
    if not app.config.get("url") and settings.apps_parent_domain:
        app.config = {**app.config, "url": f"https://{app.slug}.{settings.apps_parent_domain}"}
    await _audit(
        db,
        actor,
        "application.site.publish",
        app,
        {"release": release.id, "filename": release.filename, "size": release.size,
         "files": release.files, "sha256": release.sha256},
    )  # fmt: skip
    await db.commit()
    return _site_out(settings, app.slug)


async def rollback_site(
    db: AsyncSession, settings: Settings, application_id: uuid.UUID, *, actor: str
) -> SiteOut:
    app = await _internal_app(db, application_id)
    if settings.apps_dir is None:
        raise SiteUnavailable()
    release = await asyncio.to_thread(site.rollback, settings.apps_dir, app.slug)
    await _audit(db, actor, "application.site.rollback", app, {"release": release.id})
    await db.commit()
    return _site_out(settings, app.slug)
