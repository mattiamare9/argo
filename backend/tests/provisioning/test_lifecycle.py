from datetime import UTC, datetime, timedelta

import httpx
import pytest

from app.core.config import Settings
from app.modules import employees, jobs, provisioning
from app.modules.employees import AppliedChange, ChangeKind
from app.modules.identity import IdentityError, IdentityUser, UserNotFound


def later(days: float) -> datetime:
    return datetime.now(UTC) + timedelta(days=days)


class FakeIdentity:
    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.failing: set[str] = set()
        self.users: set[str] = set()
        self.groups: dict[str, set[str]] = {}  # fuori da `calls`: solo per i test sui ruoli

    def _call(self, name: str, *args) -> None:
        self.calls.append((name, *args))
        if name in self.failing:
            raise IdentityError(f"{name} non disponibile")

    async def ensure_user(self, user: IdentityUser) -> None:
        self._call("ensure_user", user.employee_id)
        self.users.add(user.employee_id)

    async def set_enabled(self, employee_id: str, enabled: bool) -> None:
        self._call("set_enabled", employee_id, enabled)
        if employee_id not in self.users:
            raise UserNotFound(employee_id)

    async def logout(self, employee_id: str) -> None:
        self._call("logout", employee_id)

    async def send_enrollment(self, employee_id: str) -> None:
        self._call("send_enrollment", employee_id)

    async def reset_credentials(self, employee_id: str) -> None:
        self._call("reset_credentials", employee_id)

    async def grant_role(self, employee_id: str, role: str) -> None:
        self._call("grant_role", employee_id, role)

    async def set_app_groups(self, employee_id: str, groups: set[str]) -> None:
        if employee_id not in self.users:
            raise UserNotFound(employee_id)
        self.groups[employee_id] = set(groups)


class SameSession:
    """Fa da sessionmaker negli handler, riusando la sessione transazionale del test."""

    def __init__(self, session) -> None:
        self.session = session

    def __call__(self):
        return self

    async def __aenter__(self):
        return self.session

    async def __aexit__(self, *exc) -> None:
        return None


@pytest.fixture
def identity() -> FakeIdentity:
    return FakeIdentity()


@pytest.fixture
def handlers(identity, session):
    return provisioning.build_handlers(
        identity, SameSession(session), Settings(database_url="x"), httpx.AsyncClient()
    )


def change(
    eid: str, kind: ChangeKind, status: str = "ACTIVE", had_access: bool = True
) -> AppliedChange:
    return AppliedChange(
        eid, kind, status, False, f"{eid.lower()}@example.com", "Nome", eid, had_access
    )


async def sync(session, *people: tuple[str, str], first: str = "Nome") -> list[AppliedChange]:
    """Applica uno snapshot (employee_id, stato) come farebbe la sincronizzazione."""
    from app.modules import employees
    from app.modules.employees import EmployeeRecord

    records = [
        EmployeeRecord(
            employee_id=e,
            email=f"{e.lower()}@example.com",
            first_name=first,
            last_name=e,
            status=s,
        )
        for e, s in people
    ]
    plan = await employees.plan_changes(session, records)
    applied = await employees.apply_changes(session, plan, source="t", actor="t")
    await provisioning.on_changes(session, applied, triggered_by="t")
    return applied


async def drain(session, handlers, now: datetime | None = None) -> None:
    while await jobs.run_once(session, handlers, now=now):
        pass


async def invite(session, employee_ids: list[str], actor: str = "t", role: str = "adempimenti"):
    """Si invita solo chi ha un ruolo: lo sceglie il titolare, qui uno qualunque."""
    for employee_id in employee_ids:
        if await employees.get(session, employee_id):
            await employees.set_roles(session, employee_id, [role], actor=actor)
    return await provisioning.invite(session, employee_ids, actor=actor)


async def runs(session) -> dict[str, provisioning.RunOut]:
    return {r.employee_id: r for r in await provisioning.list_runs(session, only_open=False)}


async def test_new_active_employee_waits_for_an_invite(session, handlers, identity) -> None:
    await sync(session, ("E001", "ACTIVE"))
    await drain(session, handlers)
    assert identity.calls == []  # la sincronizzazione registra soltanto
    assert await runs(session) == {}

    await invite(session, ["E001"], actor="user:boss")
    await drain(session, handlers)
    # Ogni invito riparte da zero: niente passkey di chi usava l'account prima.
    assert identity.calls == [
        ("ensure_user", "E001"),
        ("reset_credentials", "E001"),
        ("set_enabled", "E001", True),
        ("send_enrollment", "E001"),
    ]
    assert (await runs(session))["E001"].status == "completed"


async def test_invite_refused_for_inactive_or_already_invited(session) -> None:
    from app.modules.employees import AccessRefused

    await sync(session, ("A1", "ACTIVE"), ("I1", "INACTIVE"))
    await invite(session, ["A1"], actor="t")
    with pytest.raises(AccessRefused, match="già un accesso"):
        await invite(session, ["A1"], actor="t")
    with pytest.raises(AccessRefused, match="non è attivo"):
        await invite(session, ["I1"], actor="t")
    with pytest.raises(LookupError):
        await invite(session, ["NESSUNO"], actor="t")


async def test_leaving_clears_access_and_returning_waits_for_a_new_invite(
    session, handlers, identity
) -> None:
    from app.modules import employees

    await sync(session, ("E001", "ACTIVE"))
    await invite(session, ["E001"], actor="t")
    await sync(session, ("E001", "INACTIVE"))
    assert (await employees.get(session, "E001")).access == "none"
    await drain(session, handlers)

    identity.calls.clear()
    applied = await sync(session, ("E001", "ACTIVE"))
    assert applied[0].kind is ChangeKind.REACTIVATED
    await drain(session, handlers)
    assert identity.calls == []  # nessuna riapertura automatica


async def test_renamed_account_is_suspended_until_the_owner_decides(
    session, handlers, identity
) -> None:
    from app.modules import employees

    await sync(session, ("E001", "ACTIVE"), first="Mario")
    await invite(session, ["E001"], actor="t")
    await drain(session, handlers)
    identity.calls.clear()

    applied = await sync(session, ("E001", "ACTIVE"), first="Luigi")
    assert applied[0].kind is ChangeKind.RENAMED
    await drain(session, handlers)
    assert ("set_enabled", "E001", False) in identity.calls
    assert ("logout", "E001") in identity.calls
    employee = await employees.get(session, "E001")
    assert (employee.access, employee.name_review_from) == ("review", "Mario E001")
    assert (await provisioning.list_runs(session, only_open=False))[0].kind == "suspension"

    # Un altro snapshot con lo stesso nome nuovo non sospende di nuovo.
    assert await sync(session, ("E001", "ACTIVE"), first="Luigi") == []  # nessun cambio

    # Era la stessa persona: l'accesso riprende con il nome aggiornato.
    identity.calls.clear()
    await provisioning.resolve_name_review(session, "E001", same_person=True, actor="t")
    await drain(session, handlers)
    assert identity.calls == [("ensure_user", "E001"), ("set_enabled", "E001", True)]
    assert (await employees.get(session, "E001")).access == "granted"


async def test_renamed_account_of_another_person_goes_back_to_invite(
    session, handlers, identity
) -> None:
    from app.modules import employees

    await sync(session, ("E001", "ACTIVE"), first="Mario")
    await invite(session, ["E001"], actor="t")
    await sync(session, ("E001", "ACTIVE"), first="Luigi")
    await drain(session, handlers)

    await provisioning.resolve_name_review(session, "E001", same_person=False, actor="t")
    assert (await employees.get(session, "E001")).access == "none"
    with pytest.raises(employees.AccessRefused):
        await provisioning.resolve_name_review(session, "E001", same_person=True, actor="t")

    identity.calls.clear()
    await invite(session, ["E001"], actor="t")
    await drain(session, handlers)
    assert ("reset_credentials", "E001") in identity.calls  # le passkey di Mario non valgono


async def test_name_changes_that_do_not_suspend(session, handlers) -> None:
    await sync(session, ("E001", "ACTIVE"), first="Mario")
    # Senza accesso non c'è niente da sospendere: si aggiorna e basta.
    assert (await sync(session, ("E001", "ACTIVE"), first="Luigi"))[0].kind is ChangeKind.UPDATED
    await invite(session, ["E001"], actor="t")
    # Maiuscole e spazi non cambiano la persona.
    applied = await sync(session, ("E001", "ACTIVE"), first="  LUIGI ")
    assert applied[0].kind is ChangeKind.UPDATED
    kinds = [r.kind for r in await provisioning.list_runs(session, only_open=False)]
    assert kinds == ["profile_update", "onboarding"]


async def test_new_inactive_employee_gets_no_account(session, handlers, identity) -> None:
    created = [change("E001", ChangeKind.CREATED, "INACTIVE")]
    assert await provisioning.on_changes(session, created, triggered_by="t") == []


async def test_offboarding_runs_every_step(session, handlers, identity) -> None:
    identity.users.add("E001")
    await provisioning.on_changes(
        session, [change("E001", ChangeKind.DEACTIVATED, "INACTIVE")], triggered_by="t"
    )
    await drain(session, handlers)
    assert ("set_enabled", "E001", False) in identity.calls
    assert ("logout", "E001") in identity.calls
    run = (await runs(session))["E001"]
    assert run.kind == "offboarding"
    assert run.status == "completed"
    assert [s.status for s in run.steps] == ["SUCCESS"] * 3


async def test_failed_step_does_not_undo_the_others_and_is_retried(
    session, handlers, identity
) -> None:
    identity.users.add("E001")
    identity.failing.add("logout")
    await provisioning.on_changes(
        session, [change("E001", ChangeKind.DEACTIVATED, "INACTIVE")], triggered_by="t"
    )
    await drain(session, handlers)
    run = (await runs(session))["E001"]
    statuses = {s.kind: s.status for s in run.steps}
    assert statuses["identity.disable"] == "SUCCESS"  # già riuscita, resta riuscita
    assert statuses["identity.logout"] == "RETRYING"
    assert run.status == "in_progress"

    identity.failing.clear()
    await drain(session, handlers, now=later(1))
    assert (await runs(session))["E001"].status == "completed"


async def test_exhausted_retries_leave_a_visible_partial_offboarding(
    session, handlers, identity
) -> None:
    identity.users.add("E001")
    identity.failing.add("logout")
    await provisioning.on_changes(
        session, [change("E001", ChangeKind.DEACTIVATED, "INACTIVE")], triggered_by="t"
    )
    for day in range(12):
        await drain(session, handlers, now=later(day))
    run = (await provisioning.list_runs(session, only_open=True))[0]
    assert run.status == "partial"
    failed = next(s for s in run.steps if s.kind == "identity.logout")
    assert failed.status == "FAILED"
    assert "logout non disponibile" in failed.last_error


async def test_offboarding_without_account_asks_for_manual_check(session, handlers) -> None:
    await provisioning.on_changes(
        session, [change("E404", ChangeKind.DEACTIVATED, "INACTIVE")], triggered_by="t"
    )
    await drain(session, handlers)
    run = (await runs(session))["E404"]
    assert run.status == "partial"  # "non trovato" non è "chiuso"
    statuses = {s.kind: s.status for s in run.steps}
    assert statuses["identity.disable"] == "MANUAL_PENDING"


async def test_leaving_without_access_or_apps_creates_no_empty_run(session) -> None:
    leaving = [change("E001", ChangeKind.DEACTIVATED, "INACTIVE", had_access=False)]
    assert await provisioning.on_changes(session, leaving, triggered_by="t") == []


async def test_profile_update_of_inactive_employee_is_ignored(session) -> None:
    updated = [change("E001", ChangeKind.UPDATED, "INACTIVE")]
    assert await provisioning.on_changes(session, updated, triggered_by="t") == []


async def test_snapshot_to_offboarding_end_to_end(api, session, login_as, identity, handlers):
    from app.modules import synchronization

    key = await synchronization.create_agent(session, "e2e")
    headers = {"Authorization": f"Bearer {key}"}

    def body(status: str) -> dict:
        record = {
            "employee_id": "E001",
            "email": "e001@example.com",
            "first_name": "Mario",
            "last_name": "Rossi",
            "status": status,
        }
        import uuid

        return {
            "snapshot_id": str(uuid.uuid4()),
            "source": "excel-hr",
            "read_at": "2026-11-21T10:00:00Z",
            "records": [record],
        }

    await api.post("/api/v1/sync/snapshots", json=body("ACTIVE"), headers=headers)
    await login_as(api, "iam-owner")
    csrf = {"X-Argo-CSRF": "1"}
    chosen = await api.put(
        "/api/employees/E001/roles", json={"roles": ["adempimenti"]}, headers=csrf
    )
    assert chosen.json()["role_state"] == "set"
    invited = await api.post(
        "/api/provisioning/invitations", json={"employee_ids": ["E001"]}, headers=csrf
    )
    assert invited.json() == {"invited": 1}
    again = await api.post(
        "/api/provisioning/invitations", json={"employee_ids": ["E001"]}, headers=csrf
    )
    assert again.status_code == 409
    resend = "/api/provisioning/invitations/E001/resend"
    api._transport.app.state.identity = identity
    assert (await api.post(resend, headers=csrf)).json() == {"status": "sent"}
    assert ("send_enrollment", "E001") in identity.calls
    missing = await api.post("/api/provisioning/invitations/E999/resend", headers=csrf)
    assert missing.status_code == 404
    await drain(session, handlers)
    await api.post("/api/v1/sync/snapshots", json=body("INACTIVE"), headers=headers)
    await drain(session, handlers)

    all_runs = (await api.get("/api/provisioning/runs")).json()
    assert [(r["kind"], r["status"]) for r in all_runs] == [
        ("offboarding", "completed"),
        ("onboarding", "completed"),
    ]
    assert ("set_enabled", "E001", False) in identity.calls


async def test_offboarding_revokes_dashboard_sessions(api, session, login_as, handlers) -> None:
    await login_as(api, "iam-owner", username="e001")
    assert (await api.get("/api/auth/me")).status_code == 200
    await provisioning.on_changes(
        session, [change("E001", ChangeKind.DEACTIVATED, "INACTIVE")], triggered_by="t"
    )
    await drain(session, handlers)
    assert (await api.get("/api/auth/me")).status_code == 401


async def test_manual_step_resolution_requires_role(api, session, login_as) -> None:
    import uuid

    response = await api.post(
        f"/api/provisioning/jobs/{uuid.uuid4()}/retry", headers={"X-Argo-CSRF": "1"}
    )
    assert response.status_code == 401
    await login_as(api, "iam-owner")
    response = await api.post(
        f"/api/provisioning/jobs/{uuid.uuid4()}/retry", headers={"X-Argo-CSRF": "1"}
    )
    assert response.status_code == 403  # il retry è solo per l'amministratore


async def test_board_shows_one_key_per_employee(api, session, login_as, handlers) -> None:
    await sync(session, ("A1", "ACTIVE"), ("A2", "ACTIVE"), ("A3", "ACTIVE"), ("I1", "INACTIVE"))
    await invite(session, ["A1", "A2"], actor="t")
    await drain(session, handlers)
    # A2 riceve un offboarding che resta in corso: la chiave è in ambra.
    await provisioning.on_changes(
        session, [change("A2", ChangeKind.DEACTIVATED, "INACTIVE")], triggered_by="t"
    )
    await login_as(api, "iam-owner")
    plates = {
        p["employee_id"]: p["keys"][0]["state"]
        for p in (await api.get("/api/provisioning/board")).json()
    }
    # A3 non è mai stato invitato: nessuna chiave, non un'anomalia.
    assert plates == {"A1": "hung", "A2": "pending", "A3": "returned", "I1": "returned"}


def test_key_state_rules() -> None:
    from app.modules.provisioning.service import key_state

    assert key_state("ACTIVE", "completed") == "hung"
    assert key_state("ACTIVE", None) == "pending"
    assert key_state("INACTIVE", None) == "returned"
    assert key_state("INACTIVE", "completed") == "returned"
    assert key_state("INACTIVE", "partial") == "pending"
    assert key_state("ACTIVE", None, "none") == "returned"
    assert key_state("ACTIVE", "completed", "review") == "pending"


def test_app_key_of_untouched_active_employee_is_hung() -> None:
    from app.modules.provisioning.service import app_key_state

    assert app_key_state("ACTIVE", None) == "hung"
    assert app_key_state("INACTIVE", None) == "returned"
    assert app_key_state("INACTIVE", "partial") == "pending"


async def test_stale_job_does_not_undo_a_newer_change(session, handlers, identity) -> None:
    """Un invito ritentato dopo che il dipendente è uscito non riapre l'account."""
    from app.modules import employees
    from app.modules.employees import EmployeeRecord

    record = EmployeeRecord(
        employee_id="E777", email="e777@x.it", first_name="N", last_name="C", status="ACTIVE"
    )
    plan = await employees.plan_changes(session, [record])
    await employees.apply_changes(session, plan, source="t", actor="t")
    identity.failing.add("send_enrollment")
    await invite(session, ["E777"], actor="t")
    await drain(session, handlers)  # provision fallisce: RETRYING

    leaving = record.model_copy(update={"status": "INACTIVE"})
    plan = await employees.plan_changes(session, [leaving])
    applied = await employees.apply_changes(session, plan, source="t", actor="t")
    await provisioning.on_changes(session, applied, triggered_by="t")
    identity.failing.clear()
    identity.calls.clear()
    await drain(session, handlers, now=later(1))

    assert ("set_enabled", "E777", True) not in identity.calls
    assert ("send_enrollment", "E777") not in identity.calls
    assert ("set_enabled", "E777", False) in identity.calls
