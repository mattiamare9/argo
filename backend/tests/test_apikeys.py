from datetime import UTC, datetime, timedelta

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select

from app.core.config import Settings
from app.modules.audit.models import AuditEvent
from app.modules.sessions.models import UserSession

CSRF = {"X-Argo-CSRF": "1"}
VALUE = "sk-ant-api03-segretissima-1234"


@pytest.fixture
def secrets_key(api) -> None:
    api._transport.app.state.settings = Settings(
        database_url="x", secrets_key=Fernet.generate_key().decode()
    )


async def confirm(session, minutes_ago: float) -> None:
    """Come dopo una conferma con passkey `minutes_ago` minuti fa."""
    row = await session.scalar(select(UserSession).where(UserSession.username == "tester"))
    row.authenticated_at = datetime.now(UTC) - timedelta(minutes=minutes_ago)
    await session.flush()


async def test_keys_crud_and_reveal_window(api, session, login_as, secrets_key) -> None:
    await login_as(api, "iam-admin")
    body = {"name": "Claude", "value": VALUE, "description": "Analisi foto", "used_by": ["scanner"]}
    created = await api.post("/api/keys", json=body, headers=CSRF)
    assert created.status_code == 201
    key = created.json()
    assert key["hint"] == "…1234"
    assert VALUE not in created.text
    assert (await api.post("/api/keys", json=body, headers=CSRF)).status_code == 409

    reveal = f"/api/keys/{key['id']}/reveal"
    assert (await api.post(reveal, headers=CSRF)).status_code == 403  # nessuna conferma
    await confirm(session, minutes_ago=11)
    assert (await api.post(reveal, headers=CSRF)).status_code == 403  # finestra scaduta
    await confirm(session, minutes_ago=2)
    for _ in range(3):  # più chiavi o più volte con una sola conferma
        assert (await api.post(reveal, headers=CSRF)).json() == {"value": VALUE}

    patched = await api.patch(
        f"/api/keys/{key['id']}", json={"value": "nuova-chiave-abcdef-9999"}, headers=CSRF
    )
    assert patched.json()["hint"] == "…9999"
    assert (await api.post(reveal, headers=CSRF)).json()["value"] == "nuova-chiave-abcdef-9999"
    listed = await api.get("/api/keys")
    assert [k["name"] for k in listed.json()] == ["Claude"]
    assert "segretissima" not in listed.text and "nuova-chiave" not in listed.text

    assert (await api.delete(f"/api/keys/{key['id']}", headers=CSRF)).status_code == 204
    actions = list(
        await session.scalars(select(AuditEvent.action).where(AuditEvent.target_type == "api_key"))
    )
    assert actions.count("api_key.reveal") == 4
    details = list(await session.scalars(select(AuditEvent.details)))
    assert not any("segretissima" in str(d) for d in details)


async def test_keys_are_admin_only(api, login_as) -> None:
    await login_as(api, "iam-owner")
    assert (await api.get("/api/keys")).status_code == 403


async def test_one_key_per_service_and_app(api, login_as, secrets_key) -> None:
    """Due chiavi Claude per la stessa app: il ponte non saprebbe quale usare."""
    await login_as(api, "iam-admin")
    base = {"value": VALUE, "provider": "claude"}
    first = await api.post(
        "/api/keys", json={**base, "name": "Claude A", "used_by": ["appunti"]}, headers=CSRF
    )
    assert first.status_code == 201
    clash = await api.post(
        "/api/keys",
        json={**base, "name": "Claude B", "used_by": ["appunti", "scanner"]},
        headers=CSRF,
    )
    assert clash.status_code == 409
    assert "Claude A" in clash.json()["detail"]
    second = await api.post(
        "/api/keys", json={**base, "name": "Claude B", "used_by": ["scanner"]}, headers=CSRF
    )
    assert second.status_code == 201
    moved = await api.patch(
        f"/api/keys/{second.json()['id']}", json={"used_by": ["appunti"]}, headers=CSRF
    )
    assert moved.status_code == 409
    openai = await api.post(  # servizio diverso: nessun conflitto
        "/api/keys",
        json={**base, "provider": "openai", "name": "OpenAI", "used_by": ["appunti"]},
        headers=CSRF,
    )
    assert openai.status_code == 201
    for box in ("scadenze", "automazione"):  # Graph: una chiave per casella, l'app nomina quale
        graph = await api.post(
            "/api/keys",
            json={
                "value": VALUE,
                "provider": "graph",
                "name": f"Outlook {box}",
                "used_by": ["appunti"],
                "tenant_id": "11111111-1111-1111-1111-111111111111",
                "client_id": "22222222-2222-2222-2222-222222222222",
                "mailbox": f"{box}@example.com",
            },
            headers=CSRF,
        )
        assert graph.status_code == 201, graph.text
