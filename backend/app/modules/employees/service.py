from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules import audit
from app.modules.employees import repository
from app.modules.employees.models import Employee
from app.modules.employees.schemas import (
    AppliedChange,
    ChangeKind,
    EmployeeOut,
    EmployeePage,
    EmployeeRecord,
    PlannedChange,
)

MAX_PAGE_SIZE = 100


def key_of(employee_id: str) -> str:
    return employee_id.strip().lower()


def _profile(record: EmployeeRecord) -> tuple[str, str, str]:
    return record.email.lower(), record.first_name, record.last_name


def _person(first_name: str, last_name: str) -> str:
    """Nome confrontabile: maiuscole e spazi non contano (\"ROSSI\" è ancora Rossi)."""
    return " ".join(f"{first_name} {last_name}".casefold().split())


async def plan_changes(session: AsyncSession, records: list[EmployeeRecord]) -> list[PlannedChange]:
    """Confronta la fonte con l'anagrafica. Non modifica nulla."""
    existing = await repository.get_by_keys(session, (key_of(r.employee_id) for r in records))
    plan = []
    for record in records:
        current = existing.get(key_of(record.employee_id))
        if current is None:
            plan.append(PlannedChange(record, ChangeKind.CREATED, profile_changed=False))
            continue
        profile_changed = _profile(record) != (current.email, current.first_name, current.last_name)
        if current.status == "ACTIVE" and record.status == "INACTIVE":
            kind = ChangeKind.DEACTIVATED
        elif current.status == "INACTIVE" and record.status == "ACTIVE":
            kind = ChangeKind.REACTIVATED
        elif current.live and _person(record.first_name, record.last_name) != _person(
            current.first_name, current.last_name
        ):
            kind = ChangeKind.RENAMED
        elif profile_changed:
            kind = ChangeKind.UPDATED
        else:
            kind = ChangeKind.UNCHANGED
        plan.append(PlannedChange(record, kind, profile_changed))
    return plan


async def find_email_conflicts(session: AsyncSession, records: list[EmployeeRecord]) -> list[str]:
    """Email della fonte già usate da dipendenti che la fonte non elenca."""
    return await repository.emails_held_outside(
        session,
        (r.email.lower() for r in records),
        (key_of(r.employee_id) for r in records),
    )


async def count_missing(session: AsyncSession, records: list[EmployeeRecord]) -> int:
    """Dipendenti noti ad Argo ma assenti dalla fonte. Non vengono mai disattivati."""
    return await repository.count_not_in(session, (key_of(r.employee_id) for r in records))


async def apply_changes(
    session: AsyncSession, plan: list[PlannedChange], *, source: str, actor: str
) -> list[AppliedChange]:
    """Applica il piano nella transazione del chiamante (nessun commit)."""
    existing = await repository.get_by_keys(session, (key_of(c.record.employee_id) for c in plan))
    now = datetime.now(UTC)
    applied = []
    for change in plan:
        if change.kind is ChangeKind.UNCHANGED:
            continue
        record = change.record
        email, first_name, last_name = _profile(record)
        employee = existing.get(key_of(record.employee_id))
        had_access = employee is not None and employee.live
        if change.kind is ChangeKind.RENAMED:
            employee.name_review_from = f"{employee.first_name} {employee.last_name}"
        if change.kind is ChangeKind.DEACTIVATED:  # al rientro si torna da invitare
            employee.access_granted_at = employee.name_review_from = None
        if employee is None:
            employee = Employee(
                employee_id=record.employee_id.strip(),
                employee_key=key_of(record.employee_id),
                status=record.status,
                source=source,
                email=email,
                first_name=first_name,
                last_name=last_name,
            )
            await repository.add(session, employee)
        else:
            employee.email, employee.first_name, employee.last_name = email, first_name, last_name
            employee.updated_at = now
            if employee.status != record.status:
                employee.status = record.status
                employee.status_changed_at = now
        await audit.record(
            session,
            actor=actor,
            action=f"employee.{change.kind.value}",
            outcome="success",
            target_type="employee",
            target_id=employee.employee_id,
            details={"status": record.status, "profile_changed": change.profile_changed},
        )
        applied.append(
            AppliedChange(
                employee_id=employee.employee_id,
                kind=change.kind,
                status=record.status,
                profile_changed=change.profile_changed,
                email=email,
                first_name=first_name,
                last_name=last_name,
                had_access=had_access,
            )
        )
    await session.flush()
    return applied


async def get(session: AsyncSession, employee_id: str) -> Employee | None:
    found = await repository.get_by_keys(session, [key_of(employee_id)])
    return found.get(key_of(employee_id))


class AccessRefused(Exception):
    """Il dipendente non è nello stato giusto per questa azione: il motivo è per l'utente."""


async def grant_access(session: AsyncSession, employee_id: str, *, actor: str) -> Employee:
    """Il titolare invita: da qui Argo crea l'account (nessun commit)."""
    employee = await get(session, employee_id)
    if employee is None:
        raise LookupError(employee_id)
    if employee.status != "ACTIVE":
        raise AccessRefused(f"{employee_id}: non è attivo")
    if employee.access != "none":
        raise AccessRefused(f"{employee_id}: ha già un accesso")
    employee.access_granted_at = datetime.now(UTC)
    await audit.record(
        session,
        actor=actor,
        action="employee.access_granted",
        outcome="success",
        target_type="employee",
        target_id=employee.employee_id,
    )
    return employee


async def resolve_name_review(
    session: AsyncSession, employee_id: str, *, same_person: bool, actor: str
) -> Employee:
    """Stessa persona: l'accesso riprende. Persona diversa: torna da invitare (nessun commit)."""
    employee = await get(session, employee_id)
    if employee is None:
        raise LookupError(employee_id)
    if employee.access != "review":
        raise AccessRefused(f"{employee_id}: nessuna verifica del nome in sospeso")
    previous = employee.name_review_from
    employee.name_review_from = None
    if not same_person:
        employee.access_granted_at = None
    await audit.record(
        session,
        actor=actor,
        action="employee.name_review_resolved",
        outcome="success",
        target_type="employee",
        target_id=employee.employee_id,
        details={
            "previous_name": previous,
            "current_name": f"{employee.first_name} {employee.last_name}",
            "same_person": same_person,
        },
    )
    return employee


async def list_employees(
    session: AsyncSession,
    *,
    search: str | None = None,
    status: str | None = None,
    access: str | None = None,
    newest_first: bool = False,
    page: int = 1,
    page_size: int = 50,
) -> EmployeePage:
    page_size = min(max(page_size, 1), MAX_PAGE_SIZE)
    page = max(page, 1)
    rows, total = await repository.page(
        session,
        search=search,
        status=status,
        access=access,
        newest_first=newest_first,
        offset=(page - 1) * page_size,
        limit=page_size,
    )
    return EmployeePage(
        items=[EmployeeOut.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )
