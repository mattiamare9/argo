"""Ponte delle app verso le API esterne: la chiave resta in Argo, passa solo chi ha l'app."""

import base64
import json

import httpx
import pytest
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from app.core import secrets
from app.core.config import Settings
from app.modules.apikeys.models import ApiKey

CSRF = {"X-Argo-CSRF": "1"}
CLAUDE = "sk-ant-api03-segretissima-1234"
USERS = {  # token → risposta userinfo di Keycloak
    "Bearer mario": {"email": "mario@x.it", "groups": ["app-sopralluogo", "app-movimentibanca"]},
    "Bearer luca": {"email": "luca@x.it", "groups": ["app-segnaletica"]},
}
PRIVATE = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PEM = PRIVATE.private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
).decode()


class Upstreams:
    """Keycloak (userinfo) e i servizi esterni: ricordano cosa hanno ricevuto."""

    def __init__(self) -> None:
        self.seen: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/userinfo"):
            user = USERS.get(request.headers.get("authorization", ""))
            return httpx.Response(200, json=user) if user else httpx.Response(401)
        self.seen.append(request)
        return httpx.Response(  # in streaming, come un servizio vero
            200,
            stream=httpx.ByteStream(b'{"ok": true}'),
            headers={"content-type": "application/json", "set-cookie": "x=1"},
        )


@pytest.fixture
def upstreams(api) -> Upstreams:
    fake = Upstreams()
    state = api._transport.app.state
    state.settings = Settings(database_url="x", secrets_key=Fernet.generate_key().decode())
    state.http = httpx.AsyncClient(transport=httpx.MockTransport(fake))
    return fake


def b64json(part: str) -> dict:
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


async def test_only_people_with_the_app_reach_the_service_and_never_see_the_key(
    api, login_as, upstreams
) -> None:
    await login_as(api, "iam-admin")
    claude = {"name": "Claude", "value": CLAUDE, "provider": "claude", "used_by": ["sopralluogo"]}
    assert (await api.post("/api/keys", json=claude, headers=CSRF)).status_code == 201

    url = "/api/relay/sopralluogo/claude/v1/messages?beta=true"
    body = {"model": "claude-x", "messages": []}
    # Il cookie della dashboard non basta: serve il token.
    assert (await api.post(url, json=body)).status_code == 401
    api.cookies.clear()
    assert (
        await api.post(url, json=body, headers={"Authorization": "Bearer falso"})
    ).status_code == 401
    denied = await api.post(url, json=body, headers={"Authorization": "Bearer luca"})
    assert denied.status_code == 403 and "sopralluogo" in denied.json()["detail"]
    # Mario ha movimentibanca, ma la chiave di Claude non è assegnata a quell'app.
    no_key = await api.post(
        "/api/relay/movimentibanca/claude/v1/messages",
        json=body,
        headers={"Authorization": "Bearer mario"},
    )
    assert no_key.status_code == 403 and "Chiavi" in no_key.json()["detail"]
    assert upstreams.seen == []

    ok = await api.post(
        url,
        json=body,
        headers={
            "Authorization": "Bearer mario",
            "anthropic-version": "2023-06-01",
            "Cookie": "a=b",
        },
    )
    assert ok.status_code == 200 and ok.json() == {"ok": True}
    assert "set-cookie" not in ok.headers
    (sent,) = upstreams.seen
    assert str(sent.url) == "https://api.anthropic.com/v1/messages?beta=true"
    assert sent.headers["x-api-key"] == CLAUDE
    assert sent.headers["anthropic-version"] == "2023-06-01"
    assert "authorization" not in sent.headers and "cookie" not in sent.headers
    assert json.loads(sent.content) == body


async def test_enable_banking_calls_are_signed_with_the_private_key(
    api, login_as, upstreams
) -> None:
    await login_as(api, "iam-admin")
    base = {"name": "Enable Banking", "provider": "enablebanking", "used_by": ["movimentibanca"]}
    missing_id = await api.post("/api/keys", json=base | {"value": PEM}, headers=CSRF)
    assert missing_id.status_code == 409 and "ID" in missing_id.json()["detail"]
    not_pem = await api.post(
        "/api/keys", json=base | {"value": "abc", "client_id": "app-1"}, headers=CSRF
    )
    assert not_pem.status_code == 409
    created = await api.post(
        "/api/keys", json=base | {"value": PEM, "client_id": "app-1"}, headers=CSRF
    )
    assert created.status_code == 201 and created.json()["client_id"] == "app-1"

    api.cookies.clear()
    r = await api.get(
        "/api/relay/movimentibanca/enablebanking/aspsps?country=IT",
        headers={"Authorization": "Bearer mario"},
    )
    assert r.status_code == 200
    (sent,) = upstreams.seen
    assert str(sent.url) == "https://api.enablebanking.com/aspsps?country=IT"
    header, claims, signature = sent.headers["authorization"].removeprefix("Bearer ").split(".")
    assert b64json(header) == {"typ": "JWT", "alg": "RS256", "kid": "app-1"}
    assert b64json(claims)["aud"] == "api.enablebanking.com"
    PRIVATE.public_key().verify(  # solleva se la firma non torna
        base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4)),
        f"{header}.{claims}".encode(),
        padding.PKCS1v15(),
        hashes.SHA256(),
    )


async def test_unknown_service_and_oversized_upload(api, session, upstreams) -> None:
    settings = api._transport.app.state.settings
    session.add(
        ApiKey(
            name="Claude",
            ciphertext=secrets.encrypt(settings, CLAUDE),
            hint="…1234",
            used_by=["sopralluogo"],
            provider="claude",
            updated_by="t",
        )
    )
    await session.flush()
    headers = {"Authorization": "Bearer mario"}
    assert (await api.get("/api/relay/sopralluogo/odoo/x", headers=headers)).status_code == 404
    big = await api.post(
        "/api/relay/sopralluogo/claude/v1/x", headers=headers, content=b"0" * (31 * 1024 * 1024)
    )
    assert big.status_code == 413
    assert upstreams.seen == []
