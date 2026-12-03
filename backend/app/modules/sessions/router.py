from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ratelimit import limit_auth
from app.db.session import get_db
from app.modules.sessions import service
from app.modules.sessions.dependencies import SESSION_COOKIE, current_user, require_csrf
from app.modules.sessions.oidc import OidcClient, OidcError
from app.modules.sessions.service import CurrentUser, LoginRejected

LOGIN_COOKIE = "argo_login"

router = APIRouter(prefix="/api/auth", tags=["auth"])


class Me(BaseModel):
    username: str
    display_name: str
    email: str | None
    roles: list[str]
    confirmed_until: datetime | None  # finestra aperta dall'ultima conferma con passkey
    portal_url: str | None = None  # il portale delle app, se configurato


class LogoutResult(BaseModel):
    logout_url: str


def get_oidc(request: Request) -> OidcClient:
    oidc: OidcClient | None = request.app.state.oidc
    if oidc is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Accesso non configurato")
    return oidc


def _secure_cookies(request: Request) -> bool:
    return request.app.state.settings.environment == "production"


LOGIN_FAILED_PAGE = "/accesso-non-riuscito"


@router.get("/login", dependencies=[Depends(limit_auth)])
async def login(
    request: Request,
    next: str | None = None,
    confirm: bool = False,
    db: AsyncSession = Depends(get_db),
    oidc: OidcClient = Depends(get_oidc),
) -> RedirectResponse:
    try:
        url, state = await service.start_login(db, oidc, next, confirm=confirm)
    except OidcError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "Servizio di accesso non raggiungibile"
        ) from exc
    response = RedirectResponse(url, status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        LOGIN_COOKIE,
        state,
        max_age=int(service.LOGIN_ATTEMPT_TTL.total_seconds()),
        path="/api/auth",
        httponly=True,
        samesite="lax",
        secure=_secure_cookies(request),
    )
    return response


@router.get("/callback", dependencies=[Depends(limit_auth)])
async def callback(
    request: Request,
    state: str,
    code: str,
    db: AsyncSession = Depends(get_db),
    oidc: OidcClient = Depends(get_oidc),
) -> RedirectResponse:
    try:
        token, next_path = await service.complete_login(
            db, oidc, state=state, code=code, browser_state=request.cookies.get(LOGIN_COOKIE)
        )
    except LoginRejected:
        # Pagina della dashboard con "Accedi di nuovo", non un JSON: capita a chi lascia la pagina
        # di login aperta a lungo o la apre in due schede. Il motivo resta nel registro.
        failed = RedirectResponse(LOGIN_FAILED_PAGE, status_code=status.HTTP_303_SEE_OTHER)
        failed.delete_cookie(LOGIN_COOKIE, path="/api/auth")
        return failed
    except OidcError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "Servizio di accesso non raggiungibile"
        ) from exc
    response = RedirectResponse(next_path, status_code=status.HTTP_302_FOUND)
    response.delete_cookie(LOGIN_COOKIE, path="/api/auth")
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(service.ABSOLUTE_TIMEOUT.total_seconds()),
        path="/",
        httponly=True,
        samesite="lax",
        secure=_secure_cookies(request),
    )
    return response


@router.get("/me")
async def me(request: Request, user: CurrentUser = Depends(current_user)) -> Me:
    return Me(
        portal_url=request.app.state.settings.portal_url,
        username=user.username,
        display_name=user.display_name,
        email=user.email,
        roles=sorted(user.roles),
        confirmed_until=user.confirmed_until,
    )


@router.post("/logout", dependencies=[Depends(require_csrf)])
async def logout(
    request: Request,
    user: CurrentUser = Depends(current_user),
    db: AsyncSession = Depends(get_db),
    oidc: OidcClient = Depends(get_oidc),
) -> LogoutResult:
    await service.logout(db, request.cookies[SESSION_COOKIE], user)
    settings = request.app.state.settings
    try:
        logout_url = await oidc.end_session_url(f"{settings.public_url}/")
    except OidcError:
        logout_url = "/"  # la sessione Argo è chiusa comunque
    return LogoutResult(logout_url=logout_url)
