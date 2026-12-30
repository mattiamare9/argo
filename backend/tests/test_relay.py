"""Ponte delle app verso le API esterne: la chiave resta in Argo, passa solo chi ha l'app."""

import base64
import hashlib
import hmac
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
    "Bearer servizio": {
        "preferred_username": "service-account-svc-sopralluogo",
        "groups": ["app-sopralluogo"],
    },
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


async def test_handwriting_needs_the_app_and_no_key(api, upstreams) -> None:
    url, body = "/api/relay/sopralluogo/grafia", {"pagine": [[[[1, 2], [3, 4]]]]}
    for token, status in ((None, 401), ("Bearer falso", 401), ("Bearer luca", 403)):
        headers = {"Authorization": token} if token else {}
        assert (await api.post(url, json=body, headers=headers)).status_code == status
    assert upstreams.seen == []
    ok = await api.post(url, json=body, headers={"Authorization": "Bearer mario", "Cookie": "a=b"})
    assert ok.status_code == 200 and ok.json() == {"ok": True}
    (sent,) = upstreams.seen
    assert str(sent.url) == "http://caddy:8081/interno/grafia" and json.loads(sent.content) == body
    assert "authorization" not in sent.headers and "cookie" not in sent.headers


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
    other = base | {"name": "Enable Banking Fineco", "value": PEM, "client_id": "app-2"}
    assert (await api.post("/api/keys", json=other, headers=CSRF)).status_code == 201

    api.cookies.clear()
    r = await api.get(
        "/api/relay/movimentibanca/enablebanking/aspsps?country=IT",
        headers={"Authorization": "Bearer mario", "X-Argo-Chiave": "Enable Banking"},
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

    # Una chiave per banca: X-Argo-Chiave sceglie quale, e non arriva alla banca.
    cases = [
        ("Enable Banking Fineco", "app-2", 200),
        ("app-2", "app-2", 200),  # anche per ID applicazione: la banca la conosce così
        ("Credem", "«Credem»", 403),
        (None, "X-Argo", 400),
    ]
    for name, kid, status in cases:
        headers = {"Authorization": "Bearer mario"} | ({"X-Argo-Chiave": name} if name else {})
        r = await api.get(
            "/api/relay/movimentibanca/enablebanking/accounts",
            headers=headers,
        )
        assert r.status_code == status
        if status == 200:
            sent = upstreams.seen[-1]
            header = sent.headers["authorization"].removeprefix("Bearer ").split(".")[0]
            assert b64json(header)["kid"] == kid and "x-argo-chiave" not in sent.headers
        else:
            assert kid in r.json()["detail"]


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
    assert (await api.get("/api/relay/sopralluogo/nessuno/x", headers=headers)).status_code == 404
    big = await api.post(
        "/api/relay/sopralluogo/claude/v1/x", headers=headers, content=b"0" * (31 * 1024 * 1024)
    )
    assert big.status_code == 413
    assert upstreams.seen == []


class Microsoft(Upstreams):
    """Login Microsoft (token client-credentials) e Graph."""

    def __init__(self) -> None:
        super().__init__()
        self.tokens = 0
        self.refuse = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "login.microsoftonline.com":
            self.tokens += 1
            if self.refuse:
                reason = "AADSTS7000215: Invalid client secret."
                return httpx.Response(
                    401, json={"error": "invalid_client", "error_description": reason}
                )
            form = dict(x.split("=") for x in request.content.decode().split("&"))
            assert request.url.path == "/tenant-1/oauth2/v2.0/token"
            assert form["client_id"] == "app-1" and form["client_secret"] == "segreto-graph"
            assert form["grant_type"] == "client_credentials"
            return httpx.Response(200, json={"access_token": "GRAPH-TOKEN", "expires_in": 3599})
        return super().__call__(request)


async def test_graph_gets_an_app_only_token_and_cm_its_product_token(api, login_as) -> None:
    from app.modules.apikeys import relay

    relay._graph_tokens.clear()
    fake = Microsoft()
    state = api._transport.app.state
    state.settings = Settings(database_url="x", secrets_key=Fernet.generate_key().decode())
    state.http = httpx.AsyncClient(transport=httpx.MockTransport(fake))
    await login_as(api, "iam-admin")
    graph = {
        "name": "Graph",
        "provider": "graph",
        "value": "segreto-graph",
        "used_by": ["sopralluogo"],
    }
    missing = await api.post("/api/keys", json=graph | {"client_id": "app-1"}, headers=CSRF)
    assert missing.status_code == 409 and "tenant" in missing.json()["detail"]
    bad = await api.post(
        "/api/keys", json=graph | {"client_id": "app-1", "tenant_id": "x/../y"}, headers=CSRF
    )
    assert bad.status_code == 409
    ids = {"client_id": "app-1", "tenant_id": "tenant-1"}
    no_box = await api.post("/api/keys", json=graph | ids, headers=CSRF)
    assert no_box.status_code == 409 and "casella" in no_box.json()["detail"]
    created = await api.post(
        "/api/keys", json=graph | ids | {"mailbox": "Scadenze@x.it"}, headers=CSRF
    )
    assert created.status_code == 201 and created.json()["tenant_id"] == "tenant-1"
    assert created.json()["mailbox"] == "scadenze@x.it"
    cm = {"name": "CM", "provider": "cm", "value": "cm-product-token", "used_by": ["sopralluogo"]}
    assert (await api.post("/api/keys", json=cm, headers=CSRF)).status_code == 201

    api.cookies.clear()
    mario = {"Authorization": "Bearer mario", "X-CM-PRODUCTTOKEN": "finto"}
    for _ in range(2):  # il secondo giro riusa il token
        ok = await api.get(
            "/api/relay/sopralluogo/graph/v1.0/users/scadenze@x.it/contacts", headers=mario
        )
        assert ok.status_code == 200
    assert fake.tokens == 1
    sent = fake.seen[-1]
    assert str(sent.url) == "https://graph.microsoft.com/v1.0/users/scadenze@x.it/contacts"
    assert sent.headers["authorization"] == "Bearer GRAPH-TOKEN"
    assert "x-cm-producttoken" not in sent.headers  # quello del chiamante non passa mai

    calls_before = len(fake.seen)
    for path in (
        "v1.0/me/contacts",
        "v1.0/users/ceo@x.it/sendMail",
        "v1.0/users",
        "v1.0/$batch",
        "v1.0/users/scadenze@x.it.evil/contacts",
        "v1.0/users/scadenze@x.it/../ceo@x.it/contacts",
        "v1.0/users/mario@x.it/contacts",  # la propria casella solo per inviare
        "v1.0/users/mario@x.it/sendMail/../contacts",
    ):
        blocked = await api.post(f"/api/relay/sopralluogo/graph/{path}", json={}, headers=mario)
        assert blocked.status_code == 403, path
        assert "scadenze@x.it" in blocked.json()["detail"]
    assert len(fake.seen) == calls_before  # niente è arrivato a Microsoft
    sent_mail = await api.post(
        "/api/relay/sopralluogo/graph/v1.0/users/SCADENZE@x.it/sendMail", json={}, headers=mario
    )
    assert sent_mail.status_code == 200
    own = await api.post(
        "/api/relay/sopralluogo/graph/v1.0/users/Mario@x.it/sendMail", json={}, headers=mario
    )
    assert own.status_code == 200  # dalla propria casella, come da Outlook
    assert str(fake.seen[-1].url) == "https://graph.microsoft.com/v1.0/users/Mario@x.it/sendMail"
    own_get = await api.get(
        "/api/relay/sopralluogo/graph/v1.0/users/mario@x.it/sendMail", headers=mario
    )
    assert own_get.status_code == 403

    sms = await api.post("/api/relay/sopralluogo/cm/v1.0/message", json={}, headers=mario)
    assert sms.status_code == 200
    sent = fake.seen[-1]
    assert str(sent.url) == "https://gw.messaging.cm.com/v1.0/message"
    assert sent.headers["x-cm-producttoken"] == "cm-product-token"
    assert "authorization" not in sent.headers

    relay._graph_tokens.clear()
    fake.refuse = True
    refused = await api.get(
        "/api/relay/sopralluogo/graph/v1.0/users/scadenze@x.it/contacts", headers=mario
    )
    assert refused.status_code == 502
    assert "Invalid client secret" in refused.json()["detail"]
    assert "segreto-graph" not in refused.text


async def test_google_places_key_goes_in_its_header(api, login_as, upstreams) -> None:
    await login_as(api, "iam-admin")
    google = {
        "name": "Google",
        "provider": "google",
        "value": "AIza-segreta",
        "used_by": ["sopralluogo"],
    }
    assert (await api.post("/api/keys", json=google, headers=CSRF)).status_code == 201
    api.cookies.clear()
    ok = await api.post(
        "/api/relay/sopralluogo/google/v1/places:searchNearby",
        json={},
        headers={
            "Authorization": "Bearer mario",
            "X-Goog-Api-Key": "finta",
            "X-Goog-FieldMask": "places.id",
        },
    )
    assert ok.status_code == 200
    (sent,) = upstreams.seen
    assert str(sent.url) == "https://places.googleapis.com/v1/places:searchNearby"
    assert sent.headers["x-goog-api-key"] == "AIza-segreta"
    assert sent.headers["x-goog-fieldmask"] == "places.id"


async def test_gemini_key_goes_in_its_header(api, login_as, upstreams) -> None:
    await login_as(api, "iam-admin")
    gemini = {
        "name": "Gemini",
        "provider": "gemini",
        "value": "AIza-gem",
        "used_by": ["movimentibanca"],
    }
    assert (await api.post("/api/keys", json=gemini, headers=CSRF)).status_code == 201
    api.cookies.clear()
    ok = await api.post(
        "/api/relay/movimentibanca/gemini/v1beta/models/gemini-2.5-flash:generateContent",
        json={},
        headers={"Authorization": "Bearer mario", "X-Goog-Api-Key": "finta"},
    )
    assert ok.status_code == 200
    (sent,) = upstreams.seen
    assert str(sent.url) == (
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    )
    assert sent.headers["x-goog-api-key"] == "AIza-gem"


async def test_brevo_key_goes_in_its_header(api, login_as, upstreams) -> None:
    await login_as(api, "iam-admin")
    brevo = {"name": "Brevo", "provider": "brevo", "value": "xkeysib-1", "used_by": ["sopralluogo"]}
    assert (await api.post("/api/keys", json=brevo, headers=CSRF)).status_code == 201
    api.cookies.clear()
    ok = await api.get(
        "/api/relay/sopralluogo/brevo/v3/account",
        headers={"Authorization": "Bearer mario", "Api-Key": "finta"},
    )
    assert ok.status_code == 200
    (sent,) = upstreams.seen
    assert str(sent.url) == "https://api.brevo.com/v3/account"
    assert sent.headers.get_list("api-key") == ["xkeysib-1"]  # quella del chiamante non passa


async def test_android_app_origin_may_call_the_relay_without_cookies(api) -> None:
    """Le app Capacitor (origine https://localhost) passano il preflight; nessun cookie ammesso."""
    pre = await api.options(
        "/api/relay/sopralluogo/claude/v1/messages",
        headers={
            "Origin": "https://localhost",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert pre.status_code == 200
    assert pre.headers["access-control-allow-origin"] == "https://localhost"
    assert "access-control-allow-credentials" not in pre.headers
    other = await api.options(
        "/api/relay/sopralluogo/claude/v1/messages",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in other.headers


class CentroPaghe(Upstreams):
    """Login di RilevaFullWeb (grant password) e le sue API."""

    def __init__(self) -> None:
        super().__init__()
        self.logins = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/signin":
            self.logins += 1
            form = dict(x.split("=") for x in request.content.decode().split("&"))
            assert form == {"grant_type": "password", "username": "api-user", "password": "pw-cp"}
            return httpx.Response(200, json={"access_token": "CP-TOKEN", "expires_in": 3600})
        return super().__call__(request)


async def test_centropaghe_logs_in_once_and_only_reads_the_cartellino(api, login_as) -> None:
    from app.modules.apikeys import relay

    relay._cp_tokens.clear()
    fake = CentroPaghe()
    state = api._transport.app.state
    state.settings = Settings(database_url="x", secrets_key=Fernet.generate_key().decode())
    state.http = httpx.AsyncClient(transport=httpx.MockTransport(fake))
    await login_as(api, "iam-admin")
    cp = {"name": "CP", "provider": "centropaghe", "value": "pw-cp", "used_by": ["sopralluogo"]}
    missing = await api.post("/api/keys", json=cp, headers=CSRF)
    assert missing.status_code == 409 and "utente" in missing.json()["detail"]
    created = await api.post("/api/keys", json=cp | {"client_id": "api-user"}, headers=CSRF)
    assert created.status_code == 201

    api.cookies.clear()
    mario = {"Authorization": "Bearer mario"}
    base = "/api/relay/sopralluogo/centropaghe/API/CartellinoDati/CartellinoDati"
    for path in ("GetAnagrafiche", "GetCartellino", "ControlloPresente"):
        ok = await api.post(f"{base}/{path}", json={"estraiTutti": True}, headers=mario)
        assert ok.status_code == 200, path
    assert fake.logins == 1  # token riusato
    sent = fake.seen[-1]
    assert str(sent.url) == (
        "https://apicart-rilevaweb5.centropaghe.it/API/CartellinoDati/CartellinoDati/ControlloPresente"
    )
    assert sent.headers["authorization"] == "Bearer CP-TOKEN"

    for path in ("api/signin", f"{base.split('centropaghe/')[1]}/SetTimbratura", "API/Altro/Get"):
        blocked = await api.post(
            f"/api/relay/sopralluogo/centropaghe/{path}", json={}, headers=mario
        )
        assert blocked.status_code == 403, path
    assert len(fake.seen) == 3


class OdooEplan:
    """Odoo (jsonrpc) ed Eduplanweb (token + API): ricordano cosa hanno ricevuto."""

    def __init__(self) -> None:
        self.seen: list[httpx.Request] = []
        self.logins = 0
        self.revoked = 0  # quante risposte 401 dare, come quando Eduplanweb invalida il token
        self.drops = 0  # quante connessioni chiuse dall'altra parte prima di rispondere

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/userinfo"):
            user = USERS.get(request.headers.get("authorization", ""))
            return httpx.Response(200, json=user) if user else httpx.Response(401)
        if request.url.path == "/connect/token":
            self.logins += 1
            return httpx.Response(200, json={"access_token": "EP-TOKEN", "expires_in": 3600})
        if request.url.path == "/web/session/authenticate":
            self.logins += 1
            ok = json.loads(request.content)["params"]["password"] == "pw-web"
            return httpx.Response(
                200, json={"result": {"uid": 7} if ok else None},
                headers={"set-cookie": f"session_id=S{self.logins}; Path=/"} if ok else {},
            )  # fmt: skip
        if request.url.path.startswith("/report/pdf/"):
            self.seen.append(request)
            if request.headers.get("cookie") != f"session_id=S{self.logins}" or self.revoked:
                self.revoked = max(0, self.revoked - 1)
                return httpx.Response(
                    303, headers={"location": "/web/login"}, stream=httpx.ByteStream(b"")
                )
            return httpx.Response(
                200, headers={"content-type": "application/pdf"}, stream=httpx.ByteStream(b"%PDF-1")
            )
        body = json.loads(request.content or b"{}")
        if body.get("params", {}).get("service") == "common":
            self.logins += 1
            return httpx.Response(200, json={"result": 7})
        if self.drops:
            self.drops -= 1
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.")
        self.seen.append(request)
        if self.revoked and request.url.path.startswith("/api/"):
            self.revoked -= 1
            return httpx.Response(401, stream=httpx.ByteStream(b""))
        # in streaming, come un servizio vero
        return httpx.Response(200, stream=httpx.ByteStream(b'{"result": []}'))


async def test_odoo_adds_credentials_in_the_body_and_only_reads(api, login_as) -> None:
    from app.modules.apikeys import relay

    relay._odoo_uids.clear()
    fake = OdooEplan()
    state = api._transport.app.state
    state.settings = Settings(database_url="x", secrets_key=Fernet.generate_key().decode())
    state.http = httpx.AsyncClient(transport=httpx.MockTransport(fake))
    await login_as(api, "iam-admin")
    key = {"name": "Odoo", "provider": "odoo", "value": "odoo-key", "used_by": ["sopralluogo"]}
    missing = await api.post("/api/keys", json=key | {"client_id": "a@x.it"}, headers=CSRF)
    assert missing.status_code == 409
    full = key | {"client_id": "a@x.it", "tenant_id": "https://safetia.odoo.com"}
    assert (await api.post("/api/keys", json=full, headers=CSRF)).status_code == 201

    api.cookies.clear()
    servizio = {"Authorization": "Bearer servizio"}
    url = "/api/relay/sopralluogo/odoo/jsonrpc"

    def call(method: str, service: str = "object") -> dict:
        args = ["account.move", method, [[]], {"fields": ["name"]}]
        return {"jsonrpc": "2.0", "method": "call", "params": {
            "service": service, "method": "execute_kw", "args": args}}  # fmt: skip

    for _ in range(2):
        assert (await api.post(url, json=call("search_read"), headers=servizio)).status_code == 200
    assert fake.logins == 1  # uid riusato
    sent = fake.seen[-1]
    assert str(sent.url) == "https://safetia.odoo.com/jsonrpc"
    assert json.loads(sent.content)["params"]["args"][:5] == [
        "safetia",
        7,
        "odoo-key",
        "account.move",
        "search_read",
    ]
    for body in (call("write"), call("unlink"), call("search_read", "common"), {"x": 1}):
        assert (await api.post(url, json=body, headers=servizio)).status_code in (400, 403)
    other = await api.post("/api/relay/sopralluogo/odoo/web/session", json={}, headers=servizio)
    assert other.status_code == 403
    assert len(fake.seen) == 2
    fake.drops = 1  # connessione chiusa da Odoo: si riprova una volta
    assert (await api.post(url, json=call("search_read"), headers=servizio)).status_code == 200
    fake.drops = 2  # chiusa anche la seconda volta: 502
    assert (await api.post(url, json=call("search_read"), headers=servizio)).status_code == 502


async def test_odooweb_logs_in_and_only_prints_pdf(api, login_as) -> None:
    from app.modules.apikeys import relay

    relay._odoo_sessions.clear()
    fake = OdooEplan()
    state = api._transport.app.state
    state.settings = Settings(database_url="x", secrets_key=Fernet.generate_key().decode())
    state.http = httpx.AsyncClient(transport=httpx.MockTransport(fake))
    await login_as(api, "iam-admin")
    key = {
        "name": "Odoo web", "provider": "odooweb", "value": "pw-web", "used_by": ["sopralluogo"],
        "client_id": "a@x.it", "tenant_id": "https://safetia.odoo.com",
    }  # fmt: skip
    assert (await api.post("/api/keys", json=key, headers=CSRF)).status_code == 201

    api.cookies.clear()
    servizio = {"Authorization": "Bearer servizio"}
    url = "/api/relay/sopralluogo/odooweb/report/pdf/ct_invoice_notice.nehos_template/42"
    for _ in range(2):
        ok = await api.get(url, headers=servizio)
        assert ok.status_code == 200 and ok.content == b"%PDF-1"
    assert fake.logins == 1  # sessione riusata
    assert (
        str(fake.seen[-1].url)
        == "https://safetia.odoo.com/report/pdf/ct_invoice_notice.nehos_template/42"
    )
    fake.revoked = 1  # sessione scaduta: nuovo login e si riprova una volta
    assert (await api.get(url, headers=servizio)).status_code == 200 and fake.logins == 2
    n = len(fake.seen)
    for path in (
        "web/session/authenticate",
        "web#id=1",
        "report/pdf/x/1",
        "report/html/a.b/1",
        "jsonrpc",
    ):
        assert (
            await api.get(f"/api/relay/sopralluogo/odooweb/{path}", headers=servizio)
        ).status_code == 403
    assert (await api.post(url, json={}, headers=servizio)).status_code == 403
    assert len(fake.seen) == n


async def test_eplan_gets_a_token_and_only_allows_get(api, login_as) -> None:
    from app.modules.apikeys import relay

    relay._eplan_tokens.clear()
    fake = OdooEplan()
    state = api._transport.app.state
    state.settings = Settings(database_url="x", secrets_key=Fernet.generate_key().decode())
    state.http = httpx.AsyncClient(transport=httpx.MockTransport(fake))
    await login_as(api, "iam-admin")
    key = {
        "name": "Eplan", "provider": "eplan", "value": "ep-secret", "used_by": ["sopralluogo"],
        "client_id": "website", "tenant_id": "https://safetia.eplanweb.it/connect/token",
    }  # fmt: skip
    assert (await api.post("/api/keys", json=key, headers=CSRF)).status_code == 201
    bad = await api.post(
        "/api/keys", json=key | {"name": "E2", "tenant_id": "http://x"}, headers=CSRF
    )
    assert bad.status_code == 409

    api.cookies.clear()
    servizio = {"Authorization": "Bearer servizio"}
    for _ in range(2):
        ok = await api.get("/api/relay/sopralluogo/eplan/Aziende?q=1", headers=servizio)
        assert ok.status_code == 200
    assert fake.logins == 1
    sent = fake.seen[-1]
    assert str(sent.url) == "https://safetia.eplanweb.it/api/Aziende?q=1"
    assert sent.headers["authorization"] == "Bearer EP-TOKEN"
    blocked = await api.post("/api/relay/sopralluogo/eplan/Aziende", json={}, headers=servizio)
    assert blocked.status_code == 403

    fake.revoked = 1  # token invalidato prima della scadenza: un nuovo login e si riprova una volta
    assert (
        await api.get("/api/relay/sopralluogo/eplan/Aziende", headers=servizio)
    ).status_code == 200
    assert fake.logins == 2
    fake.revoked = 2  # rifiutato anche col token nuovo: il 401 arriva all'app
    assert (
        await api.get("/api/relay/sopralluogo/eplan/Aziende", headers=servizio)
    ).status_code == 401


async def test_eplan_only_chichiama_creates_leads_and_never_twice() -> None:
    from app.modules.apikeys import relay
    from app.modules.apikeys.models import ApiKey

    key = ApiKey(name="Eplan", provider="eplan")
    relay.check_scope(key, "leads", "POST", app="chichiama")
    for method, path, app in [
        ("POST", "leads", "vendite"), ("POST", "persone", "chichiama"),
        ("POST", "leads/1/tags", "chichiama"), ("PUT", "leads", "chichiama"),
        ("DELETE", "leads/1", "chichiama"),
    ]:  # fmt: skip
        with pytest.raises(relay.RelayError):
            relay.check_scope(key, path, method, app=app)


async def test_riunioni_sends_only_from_the_mailbox_of_who_is_signed_in() -> None:
    from app.modules.apikeys import relay
    from app.modules.apikeys.models import ApiKey

    key = ApiKey(name="Outlook", provider="graph", mailbox="automazione@x.it")
    relay.check_scope(key, "v1.0/users/Mario@x.it/sendMail", "POST", "mario@x.it", "riunioni")
    for method, path in [
        ("POST", "v1.0/users/automazione@x.it/sendMail"),
        ("GET", "v1.0/users/automazione@x.it/messages"),
        ("GET", "v1.0/users/mario@x.it/messages"),
        ("POST", "v1.0/users/luigi@x.it/sendMail"),
    ]:
        with pytest.raises(relay.RelayError):
            relay.check_scope(key, path, method, "mario@x.it", "riunioni")
    relay.check_scope(key, "v1.0/users/automazione@x.it/messages", app="statolavoratori")


async def test_cowork_reads_only_lessons_from_eplan() -> None:
    from app.modules.apikeys import relay
    from app.modules.apikeys.models import ApiKey

    key = ApiKey(name="Eplan", provider="eplan")
    relay.check_scope(key, "corsi/lezioni", "GET", "", "cowork")
    relay.check_scope(key, "persone", "GET", "", "riunioni")
    for method, path in [
        ("GET", "persone"),
        ("GET", "corsi"),
        ("GET", "corsi/lezioni/"),
        ("GET", "corsi/1/lezioni/2/partecipanti"),
        ("POST", "corsi/lezioni"),
    ]:
        with pytest.raises(relay.RelayError):
            relay.check_scope(key, path, method, "", "cowork")


async def test_cowork_uses_only_calendars_and_sending() -> None:
    from app.modules.apikeys import relay
    from app.modules.apikeys.models import ApiKey

    key = ApiKey(name="Outlook", provider="graph", mailbox="aula@x.it")
    base, who = "v1.0/users/aula@x.it/", "service-account-svc-cowork"
    for method, path in [
        ("GET", "calendarView"),
        ("GET", "calendars"),
        ("GET", "calendars/AA=/calendarView"),
        ("POST", "calendars/AA=/events"),
        ("DELETE", "calendars/AA=/events/BB="),
        ("POST", "sendMail"),
    ]:
        relay.check_scope(key, base + path, method, who, "cowork")
    for method, path in [
        ("GET", base + "messages"),
        ("GET", base + "mailFolders/inbox/messages"),
        ("GET", base + "contacts"),
        ("DELETE", base + "calendars/AA="),
        ("PATCH", base + "calendars/AA=/events/BB="),
        ("GET", "v1.0/users/capo@x.it/calendarView"),
    ]:
        with pytest.raises(relay.RelayError):
            relay.check_scope(key, path, method, who, "cowork")


async def test_cowork_mailboxes_are_closed_to_people(api, upstreams, monkeypatch) -> None:
    from app.modules.apikeys import relay

    monkeypatch.setitem(relay.GRAPH_SOLO, "sopralluogo", relay.GRAPH_SOLO["cowork"])
    refused = await api.get(
        "/api/relay/sopralluogo/graph/v1.0/users/aula@x.it/calendarView",
        headers={"Authorization": "Bearer mario"},
    )
    assert refused.status_code == 403 and "servizio" in refused.json()["detail"]


@pytest.mark.parametrize(("method", "tries"), [("GET", 2), ("POST", 1)])
async def test_eplan_repeats_reads_but_not_writes(monkeypatch, method, tries) -> None:
    from app.modules.apikeys import relay
    from app.modules.apikeys.models import ApiKey

    seen = []

    def drop(request: httpx.Request) -> httpx.Response:
        seen.append(request.method)
        raise httpx.ReadError("chiusa", request=request)

    async def auth(*_) -> dict[str, str]:
        return {}

    monkeypatch.setattr(relay, "credentials", auth)
    async with httpx.AsyncClient(transport=httpx.MockTransport(drop)) as http:
        with pytest.raises(relay.RelayError):
            await relay.send(
                http, Settings(database_url="x"), ApiKey(name="Eplan", provider="eplan"),
                method=method, path="leads", query="", headers={}, body=b"{}", app="chichiama",
            )  # fmt: skip
    assert len(seen) == tries


@pytest.mark.parametrize("provider", ["eplan", "odoo", "odooweb"])
async def test_company_data_is_only_for_services_never_for_people(
    api, login_as, upstreams, provider
) -> None:
    await login_as(api, "iam-admin")
    key = {
        "name": provider, "provider": provider, "value": "segreto", "used_by": ["sopralluogo"],
        "client_id": "a@x.it", "tenant_id": "https://safetia.example/x",
    }  # fmt: skip
    assert (await api.post("/api/keys", json=key, headers=CSRF)).status_code == 201
    api.cookies.clear()
    r = await api.get(
        f"/api/relay/sopralluogo/{provider}/x", headers={"Authorization": "Bearer mario"}
    )
    assert r.status_code == 403 and "servizio" in r.json()["detail"]
    assert upstreams.seen == []


class Dropbox:
    """Dropbox: login (codice e refresh), account di un team, link della cartella, caricamenti."""

    def __init__(self) -> None:
        self.seen: list[httpx.Request] = []
        self.refreshes = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/userinfo"):
            user = USERS.get(request.headers.get("authorization", ""))
            return httpx.Response(200, json=user) if user else httpx.Response(401)
        if path == "/oauth2/token":
            form = dict(httpx.QueryParams(request.content.decode()))
            if form["grant_type"] == "authorization_code":
                if form["code"] != "CODICE" or form["client_secret"] != "app-secret":
                    return httpx.Response(400, json={"error": "invalid_grant"})
                return httpx.Response(200, json={"access_token": "A0", "refresh_token": "R1"})
            assert form["refresh_token"] == "R1" and form["client_id"] == "app-key"
            self.refreshes += 1
            return httpx.Response(200, json={"access_token": "A1", "expires_in": 14400})
        if path == "/2/users/get_current_account":
            info = {".tag": "team", "root_namespace_id": "99", "home_namespace_id": "11"}
            return httpx.Response(200, json={"root_info": info})
        if path == "/2/sharing/get_shared_link_metadata":
            assert request.headers["dropbox-api-path-root"] == '{".tag": "root", "root": "99"}'
            assert json.loads(request.content) == {"url": "https://www.dropbox.com/scl/fo/x"}
            return httpx.Response(200, json={".tag": "folder", "path_lower": "/doc-sa/movim"})
        self.seen.append(request)
        return httpx.Response(200, stream=httpx.ByteStream(b'{"name": "f.xlsx"}'))


async def test_dropbox_connects_with_a_code_and_uploads_only_into_its_folder(api, login_as) -> None:
    from app.modules.apikeys import relay

    relay._dropbox_tokens.clear()
    fake = Dropbox()
    state = api._transport.app.state
    state.settings = Settings(database_url="x", secrets_key=Fernet.generate_key().decode())
    state.http = httpx.AsyncClient(transport=httpx.MockTransport(fake))
    await login_as(api, "iam-admin")
    key = {
        "name": "Dropbox", "provider": "dropbox", "value": "app-secret", "client_id": "app-key",
        "tenant_id": "https://www.dropbox.com/scl/fo/x", "used_by": ["movimentibanca"],
    }  # fmt: skip
    assert (await api.post("/api/keys", json=key, headers=CSRF)).status_code == 409  # niente codice
    wrong = await api.post("/api/keys", json=key | {"code": "VECCHIO"}, headers=CSRF)
    assert wrong.status_code == 409 and "invalid_grant" in wrong.json()["detail"]
    created = await api.post("/api/keys", json=key | {"code": "CODICE"}, headers=CSRF)
    assert created.status_code == 201 and created.json()["tenant_id"] == "/doc-sa/movim"
    replace = await api.patch(
        f"/api/keys/{created.json()['id']}", json={"value": "x"}, headers=CSRF
    )
    assert replace.status_code == 409  # si ricollega solo con un codice nuovo

    api.cookies.clear()
    url = "/api/relay/movimentibanca/dropbox/2/files/upload"

    def upload(name: str) -> dict:
        arg = json.dumps({"path": name, "mode": "add", "autorename": True})
        return {"Authorization": "Bearer mario", "Dropbox-API-Arg": arg}

    for _ in range(2):
        ok = await api.post(url, content=b"xlsx", headers=upload("/API UniCredit.xlsx"))
        assert ok.status_code == 200
    assert fake.refreshes == 1  # token riusato
    sent = fake.seen[-1]
    assert str(sent.url) == "https://content.dropboxapi.com/2/files/upload"
    assert sent.headers["authorization"] == "Bearer A1" and sent.content == b"xlsx"
    assert json.loads(sent.headers["dropbox-api-arg"]) == {
        "path": "/doc-sa/movim/API UniCredit.xlsx", "mode": "add", "autorename": True}  # fmt: skip
    assert sent.headers["dropbox-api-path-root"] == '{".tag": "root", "root": "99"}'
    for name in ("../altro.xlsx", "/sotto/f.xlsx", ""):
        assert (await api.post(url, content=b"x", headers=upload(name))).status_code == 403
    other = await api.post(
        "/api/relay/movimentibanca/dropbox/2/files/delete_v2", json={}, headers=upload("f")
    )
    assert other.status_code == 403
    assert len(fake.seen) == 2


async def test_unicredit_signs_and_only_starts_or_checks_a_payment(api, login_as) -> None:
    seen: list[httpx.Request] = []

    def bank(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/userinfo"):
            return httpx.Response(200, json=USERS["Bearer mario"])
        seen.append(request)
        return httpx.Response(
            200,
            text='<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body>'
            "<x><response><error>false</error><rc>IGFS_000</rc><paymentID>0012</paymentID>"
            "<redirectURL>https://p.unicredit.it/a?b=1&amp;c=2</redirectURL></response></x>"
            "</s:Body></s:Envelope>",
        )

    state = api._transport.app.state
    state.settings = Settings(database_url="x", secrets_key=Fernet.generate_key().decode())
    state.http = httpx.AsyncClient(transport=httpx.MockTransport(bank))
    await login_as(api, "iam-admin")
    key = {
        "name": "UC", "provider": "unicredit", "value": "UNI_TESTKEY", "used_by": ["sopralluogo"]
    }  # fmt: skip
    assert (await api.post("/api/keys", json=key, headers=CSRF)).status_code == 409  # terminale
    key["client_id"] = "UNI_ECOM"
    assert (await api.post("/api/keys", json=key, headers=CSRF)).status_code == 201
    api.cookies.clear()
    url, auth = "/api/relay/sopralluogo/unicredit/", {"Authorization": "Bearer mario"}
    init = {
        "shopID": "CW1", "amount": 8540,
        "notifyURL": "https://x.it/?a=1&b=2", "errorURL": "https://x.it/no",
    }  # fmt: skip

    ok = await api.post(url + "init", json=init, headers=auth)
    assert ok.json() == {
        "error": "false", "rc": "IGFS_000", "paymentID": "0012",
        "redirectURL": "https://p.unicredit.it/a?b=1&c=2",
    }  # fmt: skip
    (sent,) = seen
    assert str(sent.url).startswith("https://pagamenti.unicredit.it/")
    assert "authorization" not in sent.headers
    body = sent.content.decode()
    signed = "UNI_ECOMCW1PURCHASE8540EURIThttps://x.it/?a=1&b=2https://x.it/no"
    mac = hmac.new(b"UNI_TESTKEY", signed.encode(), hashlib.sha256).digest()
    assert f"<signature>{base64.b64encode(mac).decode()}</signature>" in body
    assert "?a=1&amp;b=2" in body and "UNI_TESTKEY" not in body

    check = await api.post(url + "verify", json={"shopID": "CW1", "paymentID": "12"}, headers=auth)
    assert check.json()["rc"] == "IGFS_000" and "<u:verify>" in seen[1].content.decode()

    for op in ("credit", "voidAuth", "init/", "INIT"):
        assert (await api.post(url + op, json=init, headers=auth)).status_code == 403
    assert (await api.get(url + "init", headers=auth)).status_code == 403
    for bad in (
        {"amount": 0},
        {"amount": 1.5},
        {"amount": "8540"},
        {"tid": "altro"},
        {"shopID": "<a>"},
    ):
        assert (await api.post(url + "init", json=init | bad, headers=auth)).status_code == 422
    assert len(seen) == 2


@pytest.mark.parametrize("provider", ["stripe", "paypal"])
async def test_stripe_and_paypal_only_start_payments_and_read_receipts(
    api, login_as, provider
) -> None:
    seen: list[httpx.Request] = []

    def upstream(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/userinfo"):
            user = USERS["Bearer mario"]
            if request.headers["authorization"] == "Bearer servizio":
                user = user | {"preferred_username": "service-account-svc-sopralluogo"}
            return httpx.Response(200, json=user)
        seen.append(request)
        if request.url.path == "/v1/oauth2/token":
            return httpx.Response(200, json={"access_token": "tok-pp", "expires_in": 32400})
        return httpx.Response(200, stream=httpx.ByteStream(b"{}"))

    state = api._transport.app.state
    state.settings = Settings(database_url="x", secrets_key=Fernet.generate_key().decode())
    state.http = httpx.AsyncClient(transport=httpx.MockTransport(upstream))
    await login_as(api, "iam-admin")
    key = {"name": "P", "provider": provider, "value": "segreto", "used_by": ["sopralluogo"]}
    if provider == "paypal":
        assert (await api.post("/api/keys", json=key, headers=CSRF)).status_code == 409  # Client ID
        key["client_id"] = "cid"
    assert (await api.post("/api/keys", json=key, headers=CSRF)).status_code == 201
    api.cookies.clear()
    base, auth = f"/api/relay/sopralluogo/{provider}/", {"Authorization": "Bearer servizio"}
    ok, no = {
        "stripe": (
            [
                ("POST", "v1/checkout/sessions"),
                ("GET", "v1/checkout/sessions/cs_live_a1"),
                ("POST", "v1/checkout/sessions/cs_live_a1/expire"),
                ("GET", "v1/balance_transactions"),
            ],
            [
                ("POST", "v1/refunds"),
                ("POST", "v1/payouts"),
                ("GET", "v1/customers"),
                ("GET", "v1/checkout/sessions"),
                ("DELETE", "v1/checkout/sessions/cs_live_a1"),
            ],
        ),
        "paypal": (
            [
                ("POST", "v2/checkout/orders"),
                ("GET", "v2/checkout/orders/5O19"),
                ("POST", "v2/checkout/orders/5O19/capture"),
                ("GET", "v1/reporting/transactions"),
            ],
            [
                ("POST", "v2/payments/captures/5O19/refund"),
                ("POST", "v1/payments/payouts"),
                ("PATCH", "v2/checkout/orders/5O19"),
                ("GET", "v1/reporting/balances"),
            ],
        ),
    }[provider]
    for method, path in ok:
        assert (await api.request(method, base + path, headers=auth)).status_code == 200, path
    sent = [r for r in seen if r.url.path != "/v1/oauth2/token"]
    token = "segreto" if provider == "stripe" else "tok-pp"
    assert [r.headers["authorization"] for r in sent] == [f"Bearer {token}"] * len(ok)
    assert len(seen) - len(sent) == (provider == "paypal")  # un solo login, poi riusato
    before = len(seen)
    for method, path in no:
        assert (await api.request(method, base + path, headers=auth)).status_code == 403, path
    # una persona, dal browser, mai
    person = await api.get(base + ok[1][1], headers={"Authorization": "Bearer mario"})
    assert person.status_code == 403 and len(seen) == before
