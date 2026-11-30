from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.employees import service
from app.modules.employees.schemas import EmployeeOut, EmployeePage, RoleOut, RolesIn
from app.modules.sessions import CurrentUser, require_csrf, require_role

DASHBOARD = require_role("iam-admin", "iam-owner")
router = APIRouter(prefix="/api/employees", tags=["employees"])
roles_router = APIRouter(prefix="/api/roles", tags=["employees"])


@router.get("", dependencies=[Depends(DASHBOARD)])
async def list_employees(
    search: str | None = Query(None, max_length=100),
    status: Literal["ACTIVE", "INACTIVE"] | None = None,
    access: Literal["none", "granted", "review"] | None = None,
    role_state: Literal["none", "not_none"] | None = None,
    sort: Literal["name", "newest"] = "name",
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=service.MAX_PAGE_SIZE),
    db: AsyncSession = Depends(get_db),
) -> EmployeePage:
    return await service.list_employees(
        db,
        search=search,
        status=status,
        access=access,
        role_state=role_state,
        newest_first=sort == "newest",
        page=page,
        page_size=page_size,
    )


@router.put("/{employee_id}/roles", dependencies=[Depends(require_csrf)])
async def set_roles(
    employee_id: str,
    data: RolesIn,
    user: CurrentUser = Depends(DASHBOARD),  # chi invita sceglie anche il ruolo
    db: AsyncSession = Depends(get_db),
) -> EmployeeOut:
    """I permessi nelle app si riallineano dal worker entro un minuto."""
    try:
        employee = await service.set_roles(
            db, employee_id, data.roles, actor=f"user:{user.username}"
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dipendente non trovato") from exc
    except service.UnknownRole as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    await db.commit()
    return EmployeeOut.model_validate(employee)


@roles_router.get("", dependencies=[Depends(DASHBOARD)])
async def list_roles(db: AsyncSession = Depends(get_db)) -> list[RoleOut]:
    return await service.list_roles(db)
