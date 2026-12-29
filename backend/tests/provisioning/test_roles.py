"""Ruoli, matrice app↔ruoli e gruppi "app-*" in Keycloak."""

import httpx
import pytest

from app.core.config import Settings
from app.modules import employees, provisioning
from app.modules.applications import Application
from app.modules.applications.models import ApplicationRole
from app.modules.provisioning.service import board
from tests.provisioning.test_lifecycle import FakeIdentity, SameSession, drain, invite, sync


def sso(slug: str, *roles: str) -> Application:
    return Application(
        slug=slug,
        name=slug.capitalize(),
        connector="sso",
        config={},
        role_links=[ApplicationRole(role_slug=r) for r in roles],
    )


@pytest.fixture
def identity() -> FakeIdentity:
    return FakeIdentity()


@pytest.fixture
def handlers(identity, session):
    return provisioning.build_handlers(
        identity, SameSession(session), Settings(database_url="x"), httpx.AsyncClient()
    )


@pytest.fixture
async def apps(session):
    found = [sso("sopralluogo", "adempimenti", "esterni"), sso("banca", "amministrazione")]
    session.add_all(found)
    await session.flush()
    return found


async def test_role_choice_and_invite_gate(session) -> None:
    await sync(session, ("E001", "ACTIVE"), ("E002", "ACTIVE"))
    with pytest.raises(employees.AccessRefused, match="scegli prima il ruolo"):
        await provisioning.invite(session, ["E001"], actor="t")
    with pytest.raises(employees.UnknownRole):
        await employees.set_roles(session, "E001", ["capo"], actor="t")

    await employees.set_roles(session, "E002", [], actor="t")  # Nessun ruolo: non da invitare
    with pytest.raises(employees.AccessRefused, match="scegli prima il ruolo"):
        await provisioning.invite(session, ["E002"], actor="t")
    hidden = await employees.list_employees(session, role_state="none")
    shown = await employees.list_employees(session, role_state="not_none")
    assert [e.employee_id for e in hidden.items] == ["E002"]
    assert [(e.employee_id, e.role_state) for e in shown.items] == [("E001", "unset")]

    # Cambio di idea sullo stesso ruolo: nessun conflitto di chiave.
    await employees.set_roles(session, "E001", ["esterni"], actor="t")
    await employees.set_roles(session, "E001", ["esterni", "adempimenti"], actor="t")
    await session.flush()
    assert (await employees.get(session, "E001")).roles == ["adempimenti", "esterni"]


async def test_groups_follow_role_matrix_and_access(session, handlers, identity, apps) -> None:
    await sync(session, ("E001", "ACTIVE"), ("E002", "ACTIVE"), ("E003", "ACTIVE"))
    await invite(session, ["E001"], role="esterni")
    await invite(session, ["E002"], role="admin")  # Admin: tutte le app interne
    await employees.set_roles(session, "E003", ["amministrazione"], actor="t")  # non invitato
    await drain(session, handlers)
    assert identity.groups == {
        "E001": {"app-ruolo-esterni", "app-sopralluogo"},
        "E002": {"app-banca", "app-ruolo-admin", "app-sopralluogo"},
    }
    assert await provisioning.reconcile_app_groups(session) == 0  # già allineati

    # Cambio di ruolo: il worker se ne accorge e accoda l'aggiornamento.
    await employees.set_roles(session, "E001", ["amministrazione"], actor="t")
    assert await provisioning.reconcile_app_groups(session) == 1
    latest = (await provisioning.list_runs(session, only_open=False))[0]
    assert (latest.employee_id, latest.kind) == ("E001", "access_update")
    await drain(session, handlers)
    assert identity.groups["E001"] == {"app-banca", "app-ruolo-amministrazione"}

    # Cambio di matrice e app spenta: anche questi si propagano.
    banca, sopralluogo = apps[1], apps[0]
    banca.role_links = []
    sopralluogo.enabled = False
    await session.flush()
    assert await provisioning.reconcile_app_groups(session) == 2
    await drain(session, handlers)
    assert identity.groups == {
        "E001": {"app-ruolo-amministrazione"},
        "E002": {"app-banca", "app-ruolo-admin"},
    }
    assert "E003" not in identity.groups  # senza accesso nessun gruppo


async def test_departure_skips_group_sync_and_board_shows_internal_apps(
    session, handlers, identity, apps
) -> None:
    await sync(session, ("E001", "ACTIVE"))
    await invite(session, ["E001"], role="adempimenti")
    await drain(session, handlers)
    plate = {p.employee_id: p for p in await board(session)}["E001"]
    assert [(k.name, k.state) for k in plate.keys] == [
        ("Account aziendale", "hung"),
        ("Sopralluogo", "hung"),
    ]

    await sync(session, ("E001", "INACTIVE"))
    await drain(session, handlers)
    await employees.set_roles(session, "E001", ["amministrazione"], actor="t")
    assert await provisioning.reconcile_app_groups(session) == 0  # account già chiuso
    plate = {p.employee_id: p for p in await board(session)}["E001"]
    assert [k.name for k in plate.keys] == ["Account aziendale"]


async def test_own_account_gets_every_app_and_is_never_invited_or_closed(
    session, handlers, identity, apps
) -> None:
    """L'amministratore creato a mano: tutte le app, anche nuove; la fonte non lo tocca mai."""
    identity.users.add("admin")
    await sync(session, ("E001", "ACTIVE"))
    await invite(session, ["E001"], role="esterni")  # invito partito per errore, ancora in coda
    await employees.link_own_account(session, "E001", "admin", actor="t")
    await session.flush()
    await drain(session, handlers)
    assert identity.groups == {"admin": {"app-banca", "app-ruolo-admin", "app-sopralluogo"}}
    assert identity.calls == []  # niente account, mail o passkey

    with pytest.raises(employees.AccessRefused, match="ha già un accesso"):
        await provisioning.invite(session, ["E001"], actor="t")
    for access, expected in (("none", 0), ("granted", 0), ("own", 1)):
        assert (await employees.list_employees(session, access=access)).total == expected

    session.add(sso("nuova"))
    await session.flush()
    await provisioning.reconcile_app_groups(session)
    await drain(session, handlers)
    everything = {"app-banca", "app-nuova", "app-ruolo-admin", "app-sopralluogo"}
    assert identity.groups == {"admin": everything}

    # Ruolo tolto, nome cambiato e uscita nella fonte: l'account resta com'è.
    await employees.set_roles(session, "E001", [], actor="t")
    await sync(session, ("E001", "ACTIVE"), first="Altro")
    await sync(session, ("E001", "INACTIVE"))
    await provisioning.reconcile_app_groups(session)
    await drain(session, handlers)
    assert identity.groups == {"admin": everything}
    assert identity.calls == []
    (plate,) = await board(session)
    assert {k.state for k in plate.keys} == {"hung"} and len(plate.keys) == 4
