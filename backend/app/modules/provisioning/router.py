import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules import audit, employees, jobs
from app.modules.identity import IdentityError
from app.modules.provisioning import service
from app.modules.provisioning.service import PlateOut, RunOut, board, list_runs
from app.modules.sessions import CurrentUser, require_csrf, require_role

router = APIRouter(prefix="/api/provisioning", tags=["provisioning"])
DASHBOARD = require_role("iam-admin", "iam-owner")
ADMIN = require_role("iam-admin")


@router.get("/runs", dependencies=[Depends(DASHBOARD)])
async def get_runs(only_open: bool = False, db: AsyncSession = Depends(get_db)) -> list[RunOut]:
    return await list_runs(db, only_open=only_open)


@router.get("/board", dependencies=[Depends(DASHBOARD)])
async def get_board(db: AsyncSession = Depends(get_db)) -> list[PlateOut]:
    return await board(db)


@router.post("/jobs/{job_id}/retry", dependencies=[Depends(require_csrf)])
async def retry_job(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(ADMIN),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    try:
        await jobs.retry_now(db, job_id)
    except (LookupError, ValueError) as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    await audit.record(
        db,
        actor=f"user:{user.username}",
        action="job.retry",
        outcome="success",
        target_type="job",
        target_id=str(job_id),
    )
    await db.commit()
    return {"status": "RETRYING"}


@router.post("/jobs/{job_id}/resolve", dependencies=[Depends(require_csrf)])
async def resolve_job(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(DASHBOARD),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Conferma che un'azione manuale richiesta è stata fatta."""
    try:
        await jobs.resolve_manual(db, job_id, by=user.username)
    except (LookupError, ValueError) as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    await audit.record(
        db,
        actor=f"user:{user.username}",
        action="job.manual_resolved",
        outcome="success",
        target_type="job",
        target_id=str(job_id),
    )
    await db.commit()
    return {"status": "SUCCESS"}


class InviteIn(BaseModel):
    employee_ids: list[str] = Field(min_length=1, max_length=100)


class NameReviewIn(BaseModel):
    same_person: bool


@router.post("/invitations", dependencies=[Depends(require_csrf)])
async def invite(
    body: InviteIn, user: CurrentUser = Depends(DASHBOARD), db: AsyncSession = Depends(get_db)
) -> dict[str, int]:
    """Concede l'accesso: Argo crea l'account e manda l'invito. Tutti o nessuno."""
    try:
        runs = await service.invite(
            db, list(dict.fromkeys(body.employee_ids)), actor=f"user:{user.username}"
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Dipendente non trovato: {exc}") from exc
    except employees.AccessRefused as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    await db.commit()
    return {"invited": len(runs)}


@router.post("/invitations/{employee_id}/resend", dependencies=[Depends(require_csrf)])
async def resend_invite(
    employee_id: str,
    request: Request,
    user: CurrentUser = Depends(DASHBOARD),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Rimanda l'email per la passkey a chi è già invitato (mail persa o scaduta)."""
    employee = await employees.get(db, employee_id)
    if employee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dipendente non trovato")
    if not employee.live:
        raise HTTPException(status.HTTP_409_CONFLICT, "Si reinvia solo a chi è attivo e invitato")
    identity = request.app.state.identity
    if identity is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Keycloak non è configurato")
    try:
        await identity.send_enrollment(employee.employee_id)
    except IdentityError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Invio non riuscito: {exc}") from exc
    await audit.record(
        db,
        actor=f"user:{user.username}",
        action="employee.invite_resent",
        outcome="success",
        target_type="employee",
        target_id=employee.employee_id,
    )
    await db.commit()
    return {"status": "sent"}


@router.post("/name-reviews/{employee_id}", dependencies=[Depends(require_csrf)])
async def resolve_name_review(
    employee_id: str,
    body: NameReviewIn,
    user: CurrentUser = Depends(DASHBOARD),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    try:
        await service.resolve_name_review(
            db, employee_id, same_person=body.same_person, actor=f"user:{user.username}"
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dipendente non trovato") from exc
    except employees.AccessRefused as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    await db.commit()
    return {"access": "granted" if body.same_person else "none"}
