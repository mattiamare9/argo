from collections.abc import Iterable

from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.employees.models import Employee, EmployeeRole


async def get_by_keys(session: AsyncSession, keys: Iterable[str]) -> dict[str, Employee]:
    rows = await session.scalars(select(Employee).where(Employee.employee_key.in_(list(keys))))
    return {e.employee_key: e for e in rows}


async def emails_held_outside(
    session: AsyncSession, emails: Iterable[str], keys: Iterable[str]
) -> list[str]:
    """Email già usate da dipendenti che non compaiono tra `keys`."""
    rows = await session.scalars(
        select(Employee.email).where(
            Employee.email.in_(list(emails)), Employee.employee_key.not_in(list(keys))
        )
    )
    return sorted(rows)


async def count_not_in(session: AsyncSession, keys: Iterable[str]) -> int:
    query = select(func.count()).where(Employee.employee_key.not_in(list(keys)))
    return await session.scalar(query.select_from(Employee)) or 0


async def add(session: AsyncSession, employee: Employee) -> None:
    session.add(employee)


async def page(
    session: AsyncSession,
    *,
    search: str | None,
    status: str | None,
    offset: int,
    limit: int,
    access: str | None = None,
    newest_first: bool = False,
    role_state: str | None = None,
) -> tuple[list[Employee], int]:
    query = select(Employee)
    has_role = exists().where(EmployeeRole.employee_id == Employee.id)
    if role_state == "none":  # "Nessun ruolo": scelto di non invitarli
        query = query.where(Employee.roles_chosen_at.is_not(None), ~has_role)
    elif role_state == "not_none":
        query = query.where(or_(Employee.roles_chosen_at.is_(None), has_role))
    if status:
        query = query.where(Employee.status == status)
    if access == "none":
        query = query.where(Employee.access_granted_at.is_(None), Employee.own_account.is_(None))
    elif access == "own":
        query = query.where(Employee.own_account.is_not(None))
    elif access == "review":
        query = query.where(Employee.name_review_from.is_not(None))
    elif access == "granted":
        query = query.where(
            Employee.access_granted_at.is_not(None),
            Employee.name_review_from.is_(None),
            Employee.own_account.is_(None),
        )
    if search:
        pattern = f"%{search.lower()}%"
        query = query.where(
            or_(
                Employee.employee_key.like(pattern),
                Employee.email.like(pattern),
                func.lower(Employee.first_name + " " + Employee.last_name).like(pattern),
            )
        )
    total = await session.scalar(select(func.count()).select_from(query.subquery())) or 0
    order = (Employee.last_name, Employee.first_name)
    if newest_first:  # "ultimi arrivati": per data di prima comparsa nella fonte
        order = (Employee.created_at.desc(),)
    rows = await session.scalars(
        query.order_by(*order, Employee.employee_key).offset(offset).limit(limit)
    )
    return list(rows), total
