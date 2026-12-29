import uuid

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.background import BackgroundTask

from app.db.session import get_db
from app.modules.apikeys import relay, service
from app.modules.apikeys.schemas import ApiKeyIn, ApiKeyOut, ApiKeyUpdate
from app.modules.sessions import CurrentUser, require_confirmation, require_csrf, require_role

router = APIRouter(prefix="/api/keys", tags=["keys"])
relay_router = APIRouter(prefix="/api/relay", tags=["relay"])
ADMIN = require_role("iam-admin")


def _http(exc: Exception) -> HTTPException:
    if isinstance(exc, service.KeyNotFound):
        return HTTPException(status.HTTP_404_NOT_FOUND, "Chiave non trovata")
    return HTTPException(status.HTTP_409_CONFLICT, str(exc))


@router.get("", dependencies=[Depends(ADMIN)])
async def list_keys(db: AsyncSession = Depends(get_db)) -> list[ApiKeyOut]:
    return await service.list_keys(db)


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
async def create_key(
    data: ApiKeyIn,
    request: Request,
    user: CurrentUser = Depends(ADMIN),
    db: AsyncSession = Depends(get_db),
) -> ApiKeyOut:
    try:
        return await service.create(
            db,
            request.app.state.settings,
            data,
            actor=user.username,
            http=request.app.state.http,
        )
    except service.KeyConflict as exc:
        raise _http(exc) from exc


@router.patch("/{key_id}", dependencies=[Depends(require_csrf)])
async def update_key(
    key_id: uuid.UUID,
    data: ApiKeyUpdate,
    request: Request,
    user: CurrentUser = Depends(ADMIN),
    db: AsyncSession = Depends(get_db),
) -> ApiKeyOut:
    try:
        return await service.update(
            db, request.app.state.settings, key_id, data, actor=user.username
        )
    except (service.KeyNotFound, service.KeyConflict) as exc:
        raise _http(exc) from exc


@router.delete(
    "/{key_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf)]
)
async def delete_key(
    key_id: uuid.UUID, user: CurrentUser = Depends(ADMIN), db: AsyncSession = Depends(get_db)
) -> Response:
    try:
        await service.delete(db, key_id, actor=user.username)
    except service.KeyNotFound as exc:
        raise _http(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{key_id}/reveal",
    dependencies=[Depends(require_csrf), Depends(ADMIN)],
)
async def reveal_key(
    key_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(require_confirmation),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Solo con una conferma passkey degli ultimi minuti (vale per tutte le chiavi)."""
    try:
        value = await service.reveal(db, request.app.state.settings, key_id, actor=user.username)
    except (service.KeyNotFound, service.KeyConflict) as exc:
        raise _http(exc) from exc
    return {"value": value}


@relay_router.post("/sopralluogo/grafia")
async def read_handwriting(request: Request) -> Response:
    """App Android di Sopralluogo: la versione web ci arriva dal proprio sito."""
    http, settings = request.app.state.http, request.app.state.settings
    try:
        await relay.person(http, settings, "sopralluogo", request.headers.get("authorization"))
        if int(request.headers.get("content-length") or 0) > relay.MAX_BODY:
            raise relay.RelayError(413, "Richiesta troppo grande")
        body = await request.body()
        if len(body) > relay.MAX_BODY:
            raise relay.RelayError(413, "Richiesta troppo grande")
        read = await http.post(relay.GRAFIA, content=body, timeout=relay.TIMEOUT)
    except relay.RelayError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=exc.status)
    except httpx.HTTPError:
        return JSONResponse({"detail": "Lettura gratuita non raggiungibile"}, status_code=502)
    return Response(read.content, status_code=read.status_code, media_type="application/json")


@relay_router.api_route(
    "/{app}/{provider}/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"]
)
async def relay_call(
    app: str, provider: str, path: str, request: Request, db: AsyncSession = Depends(get_db)
) -> Response:
    """Ponte verso Claude, OpenAI, Enable Banking: solo con il token Argo, mai col cookie."""
    http, settings = request.app.state.http, request.app.state.settings
    try:
        who, key = await relay.authorize(
            http,
            db,
            settings,
            app=app,
            provider=provider,
            authorization=request.headers.get("authorization"),
            key_name=request.headers.get("x-argo-chiave"),
        )
        if int(request.headers.get("content-length") or 0) > relay.MAX_BODY:
            raise relay.RelayError(413, "Richiesta troppo grande")
        body = await request.body()
        if len(body) > relay.MAX_BODY:
            raise relay.RelayError(413, "Richiesta troppo grande")
        upstream = await relay.send(
            http,
            settings,
            key,
            method=request.method,
            path=path,
            query=request.url.query,
            headers=dict(request.headers),
            body=body,
            who=who,
            app=app,
        )
    except relay.RelayError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=exc.status)
    relay.logger.info(
        "ponte %s %s %s %s/%s → %s", who, app, request.method, provider, path, upstream.status_code
    )
    return StreamingResponse(
        upstream.aiter_raw(),
        status_code=upstream.status_code,
        headers=relay.response_headers(upstream),
        background=BackgroundTask(upstream.aclose),
    )
