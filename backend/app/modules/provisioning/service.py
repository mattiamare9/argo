import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules import applications, employees, jobs
from app.modules.employees import AppliedChange, ChangeKind
from app.modules.jobs import Job, JobStatus
from app.modules.provisioning.models import LifecycleRun

# "reactivation": solo nello storico (prima i rientri riaprivano l'accesso da soli).
RunKind = Literal[
    "onboarding", "offboarding", "profile_update", "suspension", "resume", "reactivation"
]
RunStatus = Literal["in_progress", "completed", "partial"]

CLOSE_ACCESS = ["identity.disable", "identity.logout", "dashboard.revoke_sessions"]

# Passi per tipo di operazione. Ogni passo è un job indipendente: un errore su uno non
# annulla gli altri (specifica §9.1). Le app custom, la VPN e i SaaS si aggiungono qui.
STEPS: dict[str, list[str]] = {
    "onboarding": ["identity.provision"],  # solo su invito del titolare
    "profile_update": ["identity.update_profile"],
    "offboarding": CLOSE_ACCESS,  # solo per chi aveva un accesso Argo
    "suspension": CLOSE_ACCESS,  # nome cambiato: in attesa del titolare
    "resume": ["identity.update_profile", "identity.enable"],  # era la stessa persona
}

# Passi per ogni applicazione abilitata; il nome dell'app sta nell'etichetta del job.
APP_STEPS: dict[str, str] = {
    "onboarding": "app.provision",
    "offboarding": "app.deprovision",  # anche per chi non è mai stato invitato su Argo
}

STEP_LABELS = {
    "identity.provision": "Account e invito passkey",
    "identity.update_profile": "Aggiornamento anagrafica",
    "identity.enable": "Riattivazione account",
    "identity.disable": "Disattivazione account",
    "identity.logout": "Chiusura sessioni di accesso",
    "dashboard.revoke_sessions": "Chiusura sessioni dashboard Argo",
}


def run_kind(change: AppliedChange) -> RunKind | None:
    """Solo uscite e cambi di chi ha già un accesso: la creazione è sempre un invito."""
    if change.kind is ChangeKind.DEACTIVATED:
        return "offboarding"
    if change.kind is ChangeKind.RENAMED:
        return "suspension"
    if change.kind is ChangeKind.UPDATED and change.status == "ACTIVE" and change.had_access:
        return "profile_update"
    return None  # nuovi arrivi e rientri: restano da invitare


async def on_changes(
    db: AsyncSession, changes: list[AppliedChange], *, triggered_by: str
) -> list[uuid.UUID]:
    """Crea i run e i loro job nella transazione del chiamante (nessun evento perso)."""
    run_ids = []
    apps = await applications.list_enabled(db)
    for change in changes:
        kind = run_kind(change)
        if kind is None:
            continue
        steps = STEPS[kind] if change.had_access else []
        run_id = await _start_run(db, change, kind, steps, apps, triggered_by)
        if run_id:
            run_ids.append(run_id)
    return run_ids


async def invite(db: AsyncSession, employee_ids: list[str], *, actor: str) -> list[uuid.UUID]:
    """Il titolare invita: accesso concesso, account e invito passkey, account nelle app."""
    apps = await applications.list_enabled(db)
    run_ids = []
    for employee_id in employee_ids:
        employee = await employees.grant_access(db, employee_id, actor=actor)
        run_id = await _start_run(
            db, _as_change(employee), "onboarding", STEPS["onboarding"], apps, actor
        )
        run_ids.append(run_id)
    return run_ids


async def resolve_name_review(
    db: AsyncSession, employee_id: str, *, same_person: bool, actor: str
) -> uuid.UUID | None:
    """Stessa persona: l'accesso riprende. Persona diversa: resta chiuso, torna da invitare."""
    employee = await employees.resolve_name_review(
        db, employee_id, same_person=same_person, actor=actor
    )
    if not same_person:
        return None
    return await _start_run(db, _as_change(employee), "resume", STEPS["resume"], [], actor)


def _as_change(employee) -> AppliedChange:
    return AppliedChange(
        employee_id=employee.employee_id,
        kind=ChangeKind.UNCHANGED,
        status=employee.status,
        profile_changed=False,
        email=employee.email,
        first_name=employee.first_name,
        last_name=employee.last_name,
        had_access=True,
    )


async def _start_run(
    db: AsyncSession,
    change: AppliedChange,
    kind: RunKind,
    steps: list[str],
    apps: list,
    triggered_by: str,
) -> uuid.UUID | None:
    app_kind = APP_STEPS.get(kind)
    if not steps and not (app_kind and apps):
        return None  # niente da fare: nessun run vuoto in Operazioni
    run = LifecycleRun(
        employee_id=change.employee_id,
        employee_name=f"{change.first_name} {change.last_name}",
        kind=kind,
        triggered_by=triggered_by,
    )
    db.add(run)
    await db.flush()
    payload = {
        "employee_id": change.employee_id,
        "email": change.email,
        "first_name": change.first_name,
        "last_name": change.last_name,
    }
    for step in steps:
        await jobs.enqueue(db, step, payload, idempotency_key=f"{run.id}:{step}", group_id=run.id)
    for app in apps if app_kind else []:
        await jobs.enqueue(
            db,
            app_kind,
            {**payload, "app_id": str(app.id), "label": f"Account {app.name}"},
            idempotency_key=f"{run.id}:{app_kind}:{app.id}",
            group_id=run.id,
        )
    return run.id


class StepOut(BaseModel):
    job_id: uuid.UUID
    kind: str
    label: str
    status: str
    attempts: int
    last_error: str | None
    run_after: datetime
    resolved_by: str | None
    app_id: str | None = None  # solo per i passi "app.*"


class RunOut(BaseModel):
    id: uuid.UUID
    employee_id: str
    employee_name: str
    kind: RunKind
    status: RunStatus
    triggered_by: str
    created_at: datetime
    steps: list[StepOut]


def run_status(steps: list[Job]) -> RunStatus:
    return _combine({s.status for s in steps})


def _combine(statuses: set[str]) -> RunStatus:
    if statuses <= {JobStatus.SUCCESS}:
        return "completed"
    if statuses & {JobStatus.FAILED, JobStatus.MANUAL_PENDING}:
        return "partial"  # resta visibile finché non viene risolto
    return "in_progress"


async def list_runs(db: AsyncSession, *, only_open: bool, limit: int = 50) -> list[RunOut]:
    runs = list(
        await db.scalars(select(LifecycleRun).order_by(LifecycleRun.created_at.desc()).limit(limit))
    )
    steps_by_run: dict[uuid.UUID, list[Job]] = {r.id: [] for r in runs}
    for job in await jobs.by_group(db, steps_by_run):
        steps_by_run[job.group_id].append(job)
    result = []
    for run in runs:
        steps = steps_by_run[run.id]
        status = run_status(steps)
        if only_open and status == "completed":
            continue
        result.append(
            RunOut(
                id=run.id,
                employee_id=run.employee_id,
                employee_name=run.employee_name,
                kind=run.kind,
                status=status,
                triggered_by=run.triggered_by,
                created_at=run.created_at,
                steps=[
                    StepOut(
                        job_id=s.id,
                        kind=s.kind,
                        label=s.payload.get("label") or STEP_LABELS.get(s.kind, s.kind),
                        status=s.status,
                        attempts=s.attempts,
                        last_error=s.last_error,
                        run_after=s.run_after,
                        resolved_by=s.resolved_by,
                        app_id=s.payload.get("app_id"),
                    )
                    for s in steps
                ],
            )
        )
    return result


KeyState = Literal["hung", "returned", "pending"]


class KeyOut(BaseModel):
    name: str
    state: KeyState


class PlateOut(BaseModel):
    employee_id: str
    first_name: str
    last_name: str
    status: Literal["ACTIVE", "INACTIVE"]
    keys: list[KeyOut]


def key_state(status: str, last_run: RunStatus | None, access: str = "granted") -> KeyState:
    """Chiave appesa = accesso attivo; gancio vuoto = nessun accesso; ambra = da completare."""
    if last_run in ("in_progress", "partial") or access == "review":
        return "pending"
    if status == "INACTIVE" or access == "none":
        return "returned"
    # Attivo senza alcun run: l'account non è mai stato creato da Argo, va verificato.
    return "hung" if last_run == "completed" else "pending"


def app_key_state(status: str, last_run: RunStatus | None) -> KeyState:
    """Come key_state, ma un attivo mai toccato da Argo su quest'app si presume con accesso.

    Registrare un'app non deve colorare d'ambra tutto il quadro: Argo non ha creato quegli
    account, ma l'assenza di operazioni non è un problema da segnalare.
    """
    if last_run is None and status == "ACTIVE":
        return "hung"
    return key_state(status, last_run)


async def board(db: AsyncSession) -> list[PlateOut]:
    """Il quadro accessi: una targhetta per dipendente, una chiave per accesso gestito.

    Le chiavi sono l'account aziendale (identity provider) e una per ogni applicazione abilitata.
    """
    # shortcut: una sola pagina (100 persone); paginare il quadro se l'azienda cresce oltre.
    people = await employees.list_employees(db, page_size=employees.MAX_PAGE_SIZE)
    apps = await applications.list_enabled(db)
    latest: dict[str, RunStatus] = {}
    latest_app: dict[tuple[str, str], RunStatus] = {}
    for run in await list_runs(db, only_open=False, limit=1000):  # dal più recente
        # La chiave aziendale dipende solo dai passi di identità, non da quelli delle app.
        own = {s.status for s in run.steps if not s.app_id}
        latest.setdefault(run.employee_id, _combine(own))
        for step in run.steps:
            if step.app_id:
                latest_app.setdefault((run.employee_id, step.app_id), _combine({step.status}))
    return [
        PlateOut(
            employee_id=p.employee_id,
            first_name=p.first_name,
            last_name=p.last_name,
            status=p.status,
            keys=[
                KeyOut(
                    name="Account aziendale",
                    state=key_state(p.status, latest.get(p.employee_id), p.access),
                ),
                *(
                    KeyOut(
                        name=app.name,
                        state=app_key_state(p.status, latest_app.get((p.employee_id, str(app.id)))),
                    )
                    for app in apps
                ),
            ],
        )
        for p in people.items
    ]
