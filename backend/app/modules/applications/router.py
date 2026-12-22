import uuid

import anyio
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.applications import service, site
from app.modules.applications.schemas import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationUpdate,
    Portal,
    PortalApp,
    SiteOut,
)
from app.modules.sessions import (
    BearerRefused,
    CurrentUser,
    bearer_claims,
    require_confirmation,
    require_csrf,
    require_role,
)

router = APIRouter(prefix="/api/applications", tags=["applications"])
portal_router = APIRouter(prefix="/api/portal", tags=["portal"])
DASHBOARD = require_role("iam-admin", "iam-owner")
ADMIN = require_role("iam-admin")

_ERRORS = {
    service.ApplicationNotFound: (status.HTTP_404_NOT_FOUND, "Applicazione non trovata"),
    service.ApplicationConflict: (status.HTTP_409_CONFLICT, None),
    service.InvalidApplication: (status.HTTP_422_UNPROCESSABLE_CONTENT, None),
    service.SiteUnavailable: (
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "La pubblicazione delle app non è configurata su questo server (ARGO_APPS_DIR)",
    ),
    site.SiteError: (status.HTTP_422_UNPROCESSABLE_CONTENT, None),
    site.ExternalSite: (status.HTTP_409_CONFLICT, None),
}


def _http_error(exc: Exception) -> HTTPException:
    code, message = _ERRORS[type(exc)]
    return HTTPException(code, message or str(exc))


@router.get("", dependencies=[Depends(DASHBOARD)])
async def list_applications(
    request: Request, db: AsyncSession = Depends(get_db)
) -> list[ApplicationOut]:
    return await service.list_applications(db, request.app.state.settings)


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
async def create_application(
    data: ApplicationCreate,
    request: Request,
    user: CurrentUser = Depends(ADMIN),
    db: AsyncSession = Depends(get_db),
) -> ApplicationOut:
    try:
        return await service.create(db, request.app.state.settings, data, actor=user.username)
    except (service.ApplicationConflict, service.InvalidApplication) as exc:
        raise _http_error(exc) from exc


@router.patch("/{application_id}", dependencies=[Depends(require_csrf)])
async def update_application(
    application_id: uuid.UUID,
    data: ApplicationUpdate,
    request: Request,
    user: CurrentUser = Depends(ADMIN),
    db: AsyncSession = Depends(get_db),
) -> ApplicationOut:
    try:
        return await service.update(
            db, request.app.state.settings, application_id, data, actor=user.username
        )
    except (
        service.ApplicationNotFound,
        service.ApplicationConflict,
        service.InvalidApplication,
    ) as exc:
        raise _http_error(exc) from exc


@router.delete(
    "/{application_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
)
async def delete_application(
    application_id: uuid.UUID,
    user: CurrentUser = Depends(ADMIN),
    db: AsyncSession = Depends(get_db),
) -> Response:
    try:
        await service.delete(db, application_id, actor=user.username)
    except service.ApplicationNotFound as exc:
        raise _http_error(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{application_id}/site", dependencies=[Depends(DASHBOARD)])
async def site_status(
    application_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db)
) -> SiteOut:
    try:
        return await service.site_status(db, request.app.state.settings, application_id)
    except (service.ApplicationNotFound, service.InvalidApplication) as exc:
        raise _http_error(exc) from exc


@router.put("/{application_id}/site", dependencies=[Depends(require_csrf), Depends(DASHBOARD)])
async def publish_site(
    application_id: uuid.UUID,
    filename: str,
    request: Request,
    user: CurrentUser = Depends(require_confirmation),
    db: AsyncSession = Depends(get_db),
) -> SiteOut:
    """Il file (.zip o .html) è il corpo della richiesta: niente multipart, si legge a pezzi."""
    settings = request.app.state.settings
    if settings.apps_dir is None:
        raise _http_error(service.SiteUnavailable())
    too_big = HTTPException(
        status.HTTP_413_CONTENT_TOO_LARGE,
        f"Il file supera i {site.MAX_UPLOAD // 1024 // 1024} MB",
    )
    if int(request.headers.get("content-length") or 0) > site.MAX_UPLOAD:
        raise too_big
    upload = site.new_upload(settings.apps_dir)
    try:
        size = 0
        async with await anyio.open_file(upload, "wb") as out:
            async for chunk in request.stream():
                size += len(chunk)
                if size > site.MAX_UPLOAD:
                    raise too_big
                await out.write(chunk)
        if size == 0:
            raise _http_error(site.SiteError("Il file è vuoto"))
        return await service.publish_site(
            db, settings, application_id, upload, filename, actor=user.username
        )
    except (
        service.ApplicationNotFound,
        service.InvalidApplication,
        site.SiteError,
    ) as exc:
        raise _http_error(exc) from exc
    finally:
        upload.unlink(missing_ok=True)


@router.post(
    "/{application_id}/site/rollback",
    dependencies=[Depends(require_csrf), Depends(DASHBOARD)],
)
async def rollback_site(
    application_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(require_confirmation),
    db: AsyncSession = Depends(get_db),
) -> SiteOut:
    try:
        return await service.rollback_site(
            db, request.app.state.settings, application_id, actor=user.username
        )
    except (
        service.ApplicationNotFound,
        service.InvalidApplication,
        service.SiteUnavailable,
        site.SiteError,
    ) as exc:
        raise _http_error(exc) from exc


@portal_router.get("/apps")
async def my_apps(request: Request, db: AsyncSession = Depends(get_db)) -> Portal:
    """Per il portale delle app: chiamato con il token del portinaio, non col cookie di Argo."""
    try:
        claims = await bearer_claims(
            request.app.state.http, request.app.state.settings, request.headers.get("authorization")
        )
    except BearerRefused as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    groups = set(claims.get("groups") or [])
    apps = [
        a
        for a in await service.list_enabled(db)
        if a.connector == "sso" and f"app-{a.slug}" in groups
    ]
    cards = [
        PortalApp(
            slug=a.slug,
            name=a.name,
            url=(a.config or {}).get("url") or None,
            apk_url=(a.config or {}).get("apk_url") or None,
            sempre_attiva=bool((a.config or {}).get("servizio")),
        )
        for a in sorted(apps, key=lambda a: a.name.lower())
    ]
    # Chi gestisce gli accessi trova anche Argo (ruoli dal mapper "roles" del portinaio).
    if {"iam-admin", "iam-owner"} & set(claims.get("roles") or []):
        url = request.app.state.settings.public_url
        cards.insert(0, PortalApp(slug="argo", name="Argo", url=url))
    return Portal(
        name=claims.get("name") or claims.get("preferred_username") or "",
        email=claims.get("email"),
        apps=cards,
    )


@portal_router.get("/tls-ok")
async def tls_allowed(
    domain: str, request: Request, db: AsyncSession = Depends(get_db)
) -> Response:
    """Per il proxy (on_demand_tls ask): certificato solo per <slug>.<dominio> di un'app interna.

    Senza questo, chiunque punti un nome sulla VPS farebbe chiedere certificati a Let's Encrypt.
    """
    parent = request.app.state.settings.apps_parent_domain
    slug, _, rest = domain.lower().partition(".")
    ok = (
        bool(parent)
        and rest == parent
        and any(a.slug == slug and a.connector == "sso" for a in await service.list_enabled(db))
    )
    return Response(status_code=status.HTTP_200_OK if ok else status.HTTP_404_NOT_FOUND)
