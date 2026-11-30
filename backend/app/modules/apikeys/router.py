import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.apikeys import service
from app.modules.apikeys.schemas import ApiKeyIn, ApiKeyOut, ApiKeyUpdate
from app.modules.sessions import CurrentUser, require_confirmation, require_csrf, require_role

router = APIRouter(prefix="/api/keys", tags=["keys"])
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
        return await service.create(db, request.app.state.settings, data, actor=user.username)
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
