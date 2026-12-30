"""Ponte verso le API esterne: le app chiamano Argo, Argo aggiunge la chiave.

La chiave non lascia mai la VPS. Chi chiama porta un token Keycloak: le webapp lo ricevono dal
portinaio (Caddy lo mette in Authorization su /argo-api/*), gli .exe da ArgoLogin. Argo lo fa
verificare a Keycloak (userinfo: firma, scadenza, account ancora attivo) e controlla che la
persona sia nel gruppo app-<slug>; la chiave del servizio deve avere l'app in "Usata da".

    /api/relay/<app>/<servizio>/<percorso>   es. /api/relay/sopralluogo/claude/v1/messages
"""

import base64
import json
import logging
import re
import time

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import secrets
from app.core.config import Settings
from app.modules.apikeys import unicredit
from app.modules.apikeys.models import ApiKey
from app.modules.sessions import BearerRefused, bearer_claims

logger = logging.getLogger(__name__)

UPSTREAMS = {
    "claude": "https://api.anthropic.com",
    "openai": "https://api.openai.com",
    "enablebanking": "https://api.enablebanking.com",
    "graph": "https://graph.microsoft.com",
    "cm": "https://gw.messaging.cm.com",
    "google": "https://places.googleapis.com",
    "gemini": "https://generativelanguage.googleapis.com",
    "centropaghe": "https://apicart-rilevaweb5.centropaghe.it",  # RilevaFullWeb (presenze)
    "odoo": "",  # indirizzo nella chiave (tenant_id), vedi odoo_body
    "odooweb": "",  # stessa Odoo col login web: solo la stampa dei PDF (ODOO_PDF)
    "eplan": "https://safetia.eplanweb.it/api",  # Eduplanweb
    "brevo": "https://api.brevo.com",
    "dropbox": "https://content.dropboxapi.com",  # solo 2/files/upload nella cartella della chiave
    "unicredit": unicredit.URL,  # solo init e verify, firmati in unicredit.py
    "stripe": "https://api.stripe.com",  # solo PAGAMENTI
    "paypal": "https://api-m.paypal.com",  # solo PAGAMENTI
}
DROPBOX_API = "https://api.dropboxapi.com"
# Dati di tutta l'azienda (persone, fatture): solo i servizi sulla VPS (service-client.sh), mai
# il token di una persona, che dal browser leggerebbe tutto. Chi vede cosa lo decide il servizio.
SOLO_SERVIZI = {"eplan", "odoo", "odooweb", "stripe", "paypal"}
# Stripe e PayPal: creare un pagamento, seguirlo e leggere gli incassi. Mai rimborsi o prelievi.
PAGAMENTI = {
    "stripe": re.compile(
        r"POST v1/checkout/sessions(/cs_\w+/expire)?"
        r"|GET v1/(checkout/sessions/cs_\w+|balance_transactions)"
    ),
    "paypal": re.compile(
        r"POST v2/checkout/orders(/[A-Z0-9]+/capture)?"
        r"|GET (v2/checkout/orders/[A-Z0-9]+|v1/reporting/transactions)"
    ),
}
# Eduplanweb: le app leggono; unica scrittura, i lead nuovi di ChiChiama (ADR-024).
EPLAN_POST = {("chichiama", "leads")}
# Eduplanweb: app che leggono solo questo percorso. Cowork: quando la sala corsi è occupata.
EPLAN_SOLO = {"cowork": "corsi/lezioni"}
# Graph: app aperte a molte persone che spediscono solo dalla casella di chi è collegato; la
# casella della chiave non si legge né si usa (dal browser lo potrebbe fare chiunque abbia l'app).
GRAPH_SOLO_PROPRIA = {"riunioni"}
# Graph: app che dalla casella della chiave usano solo questo, e solo dal loro servizio. Cowork:
# calendari e invio; la posta di quelle caselle non si legge mai.
GRAPH_SOLO = {
    "cowork": re.compile(
        r"GET (calendarView|calendars|calendars/[^/]+/calendarView)"
        r"|POST (sendMail|calendars/[^/]+/events)"
        r"|DELETE calendars/[^/]+/events/[^/]+"
    )
}
ODOO_DB = "safetia"  # shortcut: database fisso come nello script Reminder; nella chiave se cambia
# Odoo: le app leggono soltanto (execute_kw con questi metodi), mai scritture.
ODOO_READ = {"search_read", "read", "search_count", "fields_get", "name_get"}
GRAPH_TOKEN_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"  # noqa: S105
# Token di Graph e del Centro Paghe per chiave: (versione della chiave, token, scadenza).
_graph_tokens: dict[str, tuple[str, str, float]] = {}
_cp_tokens: dict[str, tuple[str, str, float]] = {}
_eplan_tokens: dict[str, tuple[str, str, float]] = {}
_paypal_tokens: dict[str, tuple[str, str, float]] = {}
_odoo_uids: dict[str, tuple[str, int]] = {}
_odoo_sessions: dict[str, tuple[str, str]] = {}
# Odoo col login web: solo il PDF di un documento (report/pdf/<nome del report>/<id>).
ODOO_PDF = re.compile(r"^report/pdf/[a-z0-9_]+(\.[a-z0-9_]+)+/\d+$")
_dropbox_tokens: dict[str, tuple[str, str, float]] = {}
# Centro Paghe: solo letture del cartellino (Get…, ControlloPresente), mai scritture.
CP_READ = re.compile(r"^API/CartellinoDati/CartellinoDati/(Get[A-Za-z]+|ControlloPresente)$")
UNICREDIT = {"init": unicredit.Init, "verify": unicredit.Verify}
# Lettura gratuita della penna, sul server di Riunioni: niente chiave. Ci si arriva dal Caddy
# di Argo (deploy/caddy/Caddyfile), perché l'API non sta sulla rete delle app.
GRAFIA = "http://caddy:8081/interno/grafia"
MAX_BODY = 30 * 1024 * 1024  # Whisper accetta audio fino a 25 MB
TIMEOUT = httpx.Timeout(600, connect=10)  # risposte lunghe di Claude, trascrizioni
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
# Mai verso il servizio esterno: credenziali e cookie di chi chiama, intestazioni dei proxy.
DROP_REQUEST = {
    "host", "authorization", "x-api-key", "x-cm-producttoken", "x-goog-api-key", "api-key",
    "cookie", "content-length", "x-argo-chiave",
    "connection",
    "keep-alive", "te", "upgrade", "transfer-encoding", "via", "forwarded", "x-real-ip",
}  # fmt: skip
DROP_RESPONSE = {"connection", "keep-alive", "transfer-encoding", "set-cookie"}


class RelayError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


async def key_for(
    db: AsyncSession, settings: Settings, provider: str, app: str, name: str | None = None
) -> ApiKey:
    """La chiave dell'app per il servizio, o quella scelta con X-Argo-Chiave (nome o ID app).

    Il nome serve a chi ha più chiavi dello stesso servizio: Enable Banking ne vuole una per banca.
    """
    rows = await db.scalars(select(ApiKey).where(ApiKey.provider == provider).order_by(ApiKey.name))
    keys = [k for k in rows if app in k.used_by and name in (None, k.name, k.client_id)]
    if len(keys) > 1:
        raise RelayError(
            400, f"L'app {app} ha più chiavi {provider}: indica quale con X-Argo-Chiave"
        )
    key = keys[0] if keys else None
    if key is None:
        which = f"«{name}»" if name else provider
        raise RelayError(403, f"Nessuna chiave {which} è assegnata all'app {app} (pagina Chiavi)")
    return key


def load_private_key(pem: str) -> rsa.RSAPrivateKey:
    key = serialization.load_pem_private_key(pem.encode(), password=None)
    if not isinstance(key, rsa.RSAPrivateKey):
        raise ValueError("non è una chiave RSA")
    return key


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def enable_banking_jwt(pem: str, application_id: str, now: int | None = None) -> str:
    """Token firmato con la chiave privata dell'applicazione (RS256, kid = ID applicazione)."""
    now = int(time.time()) if now is None else now
    header = {"typ": "JWT", "alg": "RS256", "kid": application_id}
    claims = {
        "iss": "enablebanking.com",
        "aud": "api.enablebanking.com",
        "iat": now,
        "exp": now + 3600,
    }
    signing_input = f"{_b64(json.dumps(header).encode())}.{_b64(json.dumps(claims).encode())}"
    signature = load_private_key(pem).sign(
        signing_input.encode(), padding.PKCS1v15(), hashes.SHA256()
    )
    return f"{signing_input}.{_b64(signature)}"


async def graph_token(http: httpx.AsyncClient, key: ApiKey, secret: str) -> str:
    """Token app-only (client credentials) di Microsoft Graph, riusato finché non scade."""
    version = f"{key.updated_at.isoformat()}"  # chiave cambiata: token nuovo
    cached = _graph_tokens.get(str(key.id))
    if cached and cached[0] == version and cached[2] > time.time() + 300:
        return cached[1]
    try:
        response = await http.post(
            GRAPH_TOKEN_URL.format(tenant=key.tenant_id),
            data={
                "grant_type": "client_credentials",
                "client_id": key.client_id or "",
                "client_secret": secret,
                "scope": "https://graph.microsoft.com/.default",
            },
            timeout=httpx.Timeout(20),
        )
    except httpx.HTTPError as exc:
        raise RelayError(502, "Microsoft (login) non raggiungibile") from exc
    body = (
        response.json()
        if response.headers.get("content-type", "").startswith("application/json")
        else {}
    )
    if response.status_code != 200 or "access_token" not in body:
        reason = str(body.get("error_description") or body.get("error") or response.status_code)
        logger.warning("token Graph rifiutato per la chiave %s: %s", key.name, reason[:300])
        raise RelayError(
            502, f"Microsoft ha rifiutato la chiave «{key.name}»: {reason.splitlines()[0][:200]}"
        )
    token = body["access_token"]
    _graph_tokens[str(key.id)] = (version, token, time.time() + int(body.get("expires_in", 3599)))
    return token


async def credentials(http: httpx.AsyncClient, settings: Settings, key: ApiKey) -> dict[str, str]:
    value = secrets.decrypt(settings, key.ciphertext)
    if key.provider == "claude":
        return {"x-api-key": value}
    if key.provider in ("openai", "stripe"):
        return {"authorization": f"Bearer {value}"}
    if key.provider == "cm":
        return {"x-cm-producttoken": value}
    if key.provider == "brevo":
        return {"api-key": value}
    if key.provider in ("google", "gemini"):
        return {"x-goog-api-key": value}
    if key.provider == "graph":
        return {"authorization": f"Bearer {await graph_token(http, key, value)}"}
    if key.provider == "centropaghe":
        return {"authorization": f"Bearer {await centropaghe_token(http, key, value)}"}
    if key.provider == "eplan":
        return {"authorization": f"Bearer {await eplan_token(http, key, value)}"}
    if key.provider == "paypal":
        return {"authorization": f"Bearer {await paypal_token(http, key, value)}"}
    if key.provider == "odoo":
        return {}  # la chiave va nel corpo: odoo_body
    if key.provider == "odooweb":
        return {"cookie": f"session_id={await odoo_session(http, key, value)}"}
    if key.provider == "dropbox":
        return await dropbox_headers(http, key, value)
    try:
        return {"authorization": f"Bearer {enable_banking_jwt(value, key.client_id or '')}"}
    except ValueError as exc:
        raise RelayError(500, f"La chiave «{key.name}» non è una chiave privata valida") from exc


async def person(
    http: httpx.AsyncClient, settings: Settings, app: str, authorization: str | None
) -> dict:
    """Chi chiama, se il suo token è valido e ha l'app."""
    try:
        user = await bearer_claims(http, settings, authorization)
    except BearerRefused as exc:
        raise RelayError(exc.status, str(exc)) from exc
    if f"app-{app}" not in (user.get("groups") or []):
        logger.info("ponte negato: %s non ha l'app %s", caller(user), app)
        raise RelayError(403, f"Non hai accesso all'app {app}")
    return user


def caller(user: dict) -> str:
    return user.get("email") or user.get("preferred_username") or user.get("sub")


async def authorize(
    http: httpx.AsyncClient,
    db: AsyncSession,
    settings: Settings,
    *,
    app: str,
    provider: str,
    authorization: str | None,
    key_name: str | None = None,
) -> tuple[str, ApiKey]:
    """Chi chiama e con quale chiave; prima di leggere il corpo della richiesta."""
    if provider not in UPSTREAMS or not SLUG.match(app):
        raise RelayError(404, "Servizio sconosciuto")
    user = await person(http, settings, app, authorization)
    who = caller(user)
    # Keycloak dà questo nome agli utenti di servizio; nessuno può cambiarsi il nome utente.
    only_service = provider in SOLO_SERVIZI or (provider == "graph" and app in GRAPH_SOLO)
    if only_service and not str(user.get("preferred_username") or "").startswith(
        "service-account-"
    ):
        logger.warning("ponte negato: %s ha chiesto %s da %s", who, provider, app)
        raise RelayError(403, f"{provider} si usa solo dal servizio dell'app, non dal browser")
    return who, await key_for(db, settings, provider, app, key_name)


async def send(
    http: httpx.AsyncClient,
    settings: Settings,
    key: ApiKey,
    *,
    method: str,
    path: str,
    query: str,
    headers: dict[str, str],
    body: bytes,
    who: str = "",
    app: str = "",
) -> httpx.Response:
    """Richiesta al servizio con la chiave al posto del token; risposta in streaming."""
    check_scope(key, path, method, who, app)
    if key.provider == "unicredit":
        return await unicredit_send(http, settings, key, path, body)
    try:
        auth = await credentials(http, settings, key)
    except secrets.SecretsError as exc:
        raise RelayError(500, "Chiave non leggibile: ARGO_SECRETS_KEY") from exc
    forward = {
        k: v for k, v in headers.items()
        if k not in DROP_REQUEST and not k.startswith(("x-forwarded-", "x-auth-request-"))
    }  # fmt: skip
    base = (
        (key.tenant_id or "").rstrip("/")
        if key.provider in ("odoo", "odooweb")
        else UPSTREAMS[key.provider]
    )
    if key.provider == "odoo":
        body = await odoo_body(http, settings, key, body)
    if key.provider == "dropbox":
        forward["dropbox-api-arg"] = dropbox_arg(key, forward.get("dropbox-api-arg"))
    url = f"{base}/{path}" + (f"?{query}" if query else "")
    request = http.build_request(method, url, headers=forward | auth, content=body, timeout=TIMEOUT)
    try:
        try:
            response = await http.send(request, stream=True)
        except (httpx.ConnectError, httpx.RemoteProtocolError, httpx.ReadError) as exc:
            # connessione chiusa dall'altra parte: si riprova solo ciò che legge
            # (Odoo qui legge sempre; un lead inviato due volte in Eduplanweb sarebbe doppio)
            if key.provider != "odoo" and (key.provider, method) != ("eplan", "GET"):
                raise
            logger.warning("ponte %s: %s, riprovo una volta", key.provider, type(exc).__name__)
            request = http.build_request(
                method, url, headers=forward | auth, content=body, timeout=TIMEOUT
            )
            response = await http.send(request, stream=True)
        if key.provider == "eplan" and response.status_code == 401:
            # Eduplanweb a volte invalida il token prima della scadenza: nuovo token, una volta
            await response.aclose()
            _eplan_tokens.pop(str(key.id), None)
            auth = await credentials(http, settings, key)
            request = http.build_request(
                method, url, headers=forward | auth, content=body, timeout=TIMEOUT
            )
            response = await http.send(request, stream=True)
        if key.provider == "odooweb" and not _is_pdf(response):
            # sessione web scaduta (Odoo rimanda al login): nuovo login, una volta
            await response.aclose()
            _odoo_sessions.pop(str(key.id), None)
            auth = await credentials(http, settings, key)
            request = http.build_request(
                method, url, headers=forward | auth, content=body, timeout=TIMEOUT
            )
            response = await http.send(request, stream=True)
        return response
    except httpx.HTTPError as exc:
        logger.warning("ponte %s non raggiungibile: %s %s", key.provider, type(exc).__name__, exc)
        raise RelayError(502, f"{key.provider} non raggiungibile") from exc


async def centropaghe_token(http: httpx.AsyncClient, key: ApiKey, password: str) -> str:
    """Token di RilevaFullWeb (grant password con l'utente API), riusato finché non scade."""
    version = key.updated_at.isoformat()
    cached = _cp_tokens.get(str(key.id))
    if cached and cached[0] == version and cached[2] > time.time() + 120:
        return cached[1]
    try:
        response = await http.post(
            f"{UPSTREAMS['centropaghe']}/api/signin",
            data={"grant_type": "password", "username": key.client_id or "", "password": password},
            timeout=httpx.Timeout(30),
        )
    except httpx.HTTPError as exc:
        raise RelayError(502, "Centro Paghe non raggiungibile") from exc
    try:
        body = response.json()
    except ValueError:
        body = {}
    if response.status_code != 200 or "access_token" not in body:
        logger.warning(
            "login Centro Paghe rifiutato per la chiave %s: %s", key.name, response.status_code
        )
        raise RelayError(
            502, f"Il Centro Paghe ha rifiutato utente o password della chiave «{key.name}»"
        )
    token = body["access_token"]
    _cp_tokens[str(key.id)] = (version, token, time.time() + int(body.get("expires_in", 3600)))
    return token


async def eplan_token(http: httpx.AsyncClient, key: ApiKey, secret: str) -> str:
    """Token di Eduplanweb (client credentials all'indirizzo nella chiave), riusato finché vale."""
    version = key.updated_at.isoformat()
    cached = _eplan_tokens.get(str(key.id))
    if cached and cached[0] == version and cached[2] > time.time() + 30:
        return cached[1]
    try:
        response = await http.post(
            key.tenant_id or "",
            data={
                "grant_type": "client_credentials",
                "client_id": key.client_id or "",
                "client_secret": secret,
            },
            timeout=httpx.Timeout(30),
        )
    except httpx.HTTPError as exc:
        raise RelayError(502, "Eduplanweb (login) non raggiungibile") from exc
    try:
        body = response.json()
    except ValueError:
        body = {}
    if response.status_code != 200 or "access_token" not in body:
        logger.warning(
            "token Eduplanweb rifiutato per la chiave %s: %s", key.name, response.status_code
        )
        raise RelayError(502, f"Eduplanweb ha rifiutato la chiave «{key.name}»")
    token = body["access_token"]
    # lo script originale lo rinnovava ogni 4 minuti: senza expires_in si resta prudenti
    _eplan_tokens[str(key.id)] = (version, token, time.time() + int(body.get("expires_in", 240)))
    return token


async def paypal_token(http: httpx.AsyncClient, key: ApiKey, secret: str) -> str:
    """Token di PayPal (client credentials), riusato finché vale."""
    version = key.updated_at.isoformat()
    cached = _paypal_tokens.get(str(key.id))
    if cached and cached[0] == version and cached[2] > time.time() + 60:
        return cached[1]
    try:
        response = await http.post(
            f"{UPSTREAMS['paypal']}/v1/oauth2/token",
            data={"grant_type": "client_credentials"},
            auth=(key.client_id or "", secret),
            timeout=httpx.Timeout(20),
        )
        body = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise RelayError(502, "PayPal (login) non raggiungibile") from exc
    if response.status_code != 200 or "access_token" not in body:
        logger.warning(
            "token PayPal rifiutato per la chiave %s: %s", key.name, response.status_code
        )
        raise RelayError(502, f"PayPal ha rifiutato la chiave «{key.name}»")
    token = body["access_token"]
    _paypal_tokens[str(key.id)] = (version, token, time.time() + int(body.get("expires_in", 300)))
    return token


async def unicredit_send(
    http: httpx.AsyncClient, settings: Settings, key: ApiKey, path: str, body: bytes
) -> httpx.Response:
    """JSON dall'app, SOAP firmato verso UniCredit, JSON di ritorno."""
    try:
        data = UNICREDIT[path].model_validate_json(body)
    except ValidationError as exc:
        fields = ", ".join(str(e["loc"][0]) if e["loc"] else "corpo" for e in exc.errors())
        raise RelayError(422, f"Dati del pagamento non validi: {fields}") from exc
    try:
        secret = secrets.decrypt(settings, key.ciphertext)
        answer = await unicredit.call(http, key.client_id or "", secret, data)
    except secrets.SecretsError as exc:
        raise RelayError(500, "Chiave non leggibile: ARGO_SECRETS_KEY") from exc
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("ponte unicredit %s: %s %s", path, type(exc).__name__, exc)
        raise RelayError(502, "UniCredit non risponde") from exc
    logger.info("unicredit %s %s: %s", path, data.shopID, answer.get("rc"))
    return httpx.Response(200, stream=httpx.ByteStream(json.dumps(answer).encode()),
                          headers={"content-type": "application/json"})  # fmt: skip


def _is_pdf(response: httpx.Response) -> bool:
    return response.status_code == 200 and response.headers.get("content-type", "").startswith(
        "application/pdf"
    )


async def odoo_session(http: httpx.AsyncClient, key: ApiKey, password: str) -> str:
    """Sessione web di Odoo (login con utente e password della chiave), riusata finché vale."""
    version = key.updated_at.isoformat()
    cached = _odoo_sessions.get(str(key.id))
    if cached and cached[0] == version:
        return cached[1]
    try:
        response = await http.post(
            (key.tenant_id or "").rstrip("/") + "/web/session/authenticate",
            json={"jsonrpc": "2.0", "method": "call", "params": {
                "db": ODOO_DB, "login": key.client_id or "", "password": password}},
            timeout=httpx.Timeout(30),
        )  # fmt: skip
        body = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise RelayError(502, "Odoo (login web) non raggiungibile") from exc
    session = response.cookies.get("session_id")
    if not session or not (isinstance(body, dict) and (body.get("result") or {}).get("uid")):
        logger.warning("login web Odoo rifiutato per la chiave %s", key.name)
        raise RelayError(502, f"Odoo ha rifiutato utente o password della chiave «{key.name}»")
    _odoo_sessions[str(key.id)] = (version, session)
    return session


async def _odoo_rpc(http: httpx.AsyncClient, key: ApiKey, params: dict) -> object:
    url = (key.tenant_id or "").rstrip("/") + "/jsonrpc"
    try:
        response = await http.post(
            url,
            json={"jsonrpc": "2.0", "method": "call", "id": 1, "params": params},
            timeout=httpx.Timeout(60),
        )
        body = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise RelayError(502, "Odoo non raggiungibile") from exc
    return body.get("result") if isinstance(body, dict) else None


async def odoo_body(http: httpx.AsyncClient, settings: Settings, key: ApiKey, body: bytes) -> bytes:
    """L'app manda execute_kw senza credenziali: [modello, metodo, argomenti, opzioni].

    Argo aggiunge database, utente e chiave, e lascia passare solo le letture (ODOO_READ).
    """
    try:
        call = json.loads(body or b"{}")
        params = call["params"]
        model, method, args, kwargs = params["args"]
    except (ValueError, KeyError, TypeError) as exc:
        raise RelayError(
            400, "Per Odoo: params.args = [modello, metodo, argomenti, opzioni]"
        ) from exc
    if (
        params.get("service") != "object"
        or params.get("method") != "execute_kw"
        or method not in ODOO_READ
        or not isinstance(model, str)
    ):
        raise RelayError(403, "Da Odoo le app possono solo leggere")
    secret = secrets.decrypt(settings, key.ciphertext)
    version = key.updated_at.isoformat()
    cached = _odoo_uids.get(str(key.id))
    if cached and cached[0] == version:
        uid = cached[1]
    else:
        uid = await _odoo_rpc(
            http,
            key,
            {"service": "common", "method": "authenticate",
             "args": [ODOO_DB, key.client_id or "", secret, {}]},
        )  # fmt: skip
        if not isinstance(uid, int) or uid <= 0:
            raise RelayError(502, f"Odoo ha rifiutato utente o chiave «{key.name}»")
        _odoo_uids[str(key.id)] = (version, uid)
    params["args"] = [ODOO_DB, uid, secret, model, method, args, kwargs]
    return json.dumps(call).encode()


def check_scope(key: ApiKey, path: str, method: str = "GET", who: str = "", app: str = "") -> None:
    """Graph: solo /v1.0|beta/users/<casella della chiave>/…, più l'invio di una e-mail dalla
    propria casella (POST /users/<chi è collegato>/sendMail); tutto il resto è rifiutato.

    Senza questo, con i permessi "Applicazione" un'app potrebbe leggere o inviare da qualunque
    casella dell'azienda (altri utenti, /me, /users, $batch che contiene altre richieste).
    """
    if key.provider == "odoo":
        if method != "POST" or path != "jsonrpc":
            raise RelayError(403, "Per Odoo si usa solo POST jsonrpc")
        return
    if key.provider == "odooweb":
        if method != "GET" or not ODOO_PDF.match(path):
            raise RelayError(403, "Con il login web di Odoo le app possono solo stampare un PDF")
        return
    if key.provider == "unicredit":
        if method != "POST" or path not in UNICREDIT:
            raise RelayError(
                403, "Con UniCredit le app possono solo avviare e verificare un pagamento"
            )
        return
    if key.provider in PAGAMENTI:
        if not PAGAMENTI[key.provider].fullmatch(f"{method} {path}"):
            raise RelayError(
                403,
                f"Con {key.provider} le app possono solo creare un pagamento e leggere gli incassi",
            )
        return
    if key.provider == "eplan":
        if method != "GET" and not (method == "POST" and (app, path) in EPLAN_POST):
            raise RelayError(403, "Da Eduplanweb le app possono solo leggere")
        if path != EPLAN_SOLO.get(app, path):
            raise RelayError(403, f"Da Eduplanweb l'app {app} legge solo {EPLAN_SOLO[app]}")
        return
    if key.provider == "dropbox":
        if method != "POST" or path != "2/files/upload":
            raise RelayError(
                403, "Su Dropbox le app possono solo caricare file (POST 2/files/upload)"
            )
        return
    if key.provider == "centropaghe":
        if not CP_READ.match(path):
            raise RelayError(403, "Dal Centro Paghe le app possono solo leggere il cartellino")
        return
    if key.provider != "graph":
        return
    parts = path.split("/")
    allowed = (
        key.mailbox is not None
        and len(parts) >= 3
        and parts[0] in ("v1.0", "beta")
        and parts[1].lower() == "users"
        and not any(p in (".", "..") or "\\" in p for p in parts)
    )
    own_mail = method == "POST" and len(parts) == 4 and parts[3] == "sendMail"
    allowed = allowed and (
        (parts[2].lower() == key.mailbox and app not in GRAPH_SOLO_PROPRIA)
        or (own_mail and "@" in who and parts[2].lower() == who.lower())
    )
    if app in GRAPH_SOLO and not GRAPH_SOLO[app].fullmatch(f"{method} {'/'.join(parts[3:])}"):
        raise RelayError(403, f"L'app {app} può usare solo i calendari e l'invio di e-mail")
    if not allowed:
        raise RelayError(
            403,
            f"L'app {app} può solo inviare e-mail dalla casella di chi è collegato"
            if app in GRAPH_SOLO_PROPRIA
            else f"La chiave «{key.name}» vale solo per la casella "
            f"{key.mailbox or '(non impostata)'}",
        )


def response_headers(response: httpx.Response) -> dict[str, str]:
    return {k: v for k, v in response.headers.items() if k.lower() not in DROP_RESPONSE}


async def _dropbox(http: httpx.AsyncClient, url: str, **kwargs: object) -> dict:
    try:
        response = await http.post(url, timeout=httpx.Timeout(30), **kwargs)  # type: ignore[arg-type]
        body = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise RelayError(502, "Dropbox non raggiungibile") from exc
    if response.status_code != 200 or not isinstance(body, dict):
        reason = body.get("error_summary") or body.get("error_description") or body.get("error")
        raise RelayError(502, f"Dropbox ha rifiutato: {str(reason or response.status_code)[:200]}")
    return body


def _path_root(root: str | None) -> dict[str, str]:
    """Account di un team: i percorsi partono dallo spazio del team, non da quello personale."""
    return {"dropbox-api-path-root": json.dumps({".tag": "root", "root": root})} if root else {}


async def dropbox_connect(
    http: httpx.AsyncClient, app_key: str, app_secret: str, code: str, link: str
) -> tuple[str, str]:
    """Al salvataggio: codice → refresh token, link della cartella → percorso.

    Restituisce il valore da cifrare (segreto, refresh token, radice del team) e la cartella.
    """
    tokens = await _dropbox(
        http,
        f"{DROPBOX_API}/oauth2/token",
        data={
            "grant_type": "authorization_code",
            "code": code,
            "client_id": app_key,
            "client_secret": app_secret,
        },
    )
    auth = {"authorization": f"Bearer {tokens['access_token']}"}
    account = await _dropbox(http, f"{DROPBOX_API}/2/users/get_current_account", headers=auth)
    info = account.get("root_info") or {}
    root = info.get("root_namespace_id")
    root = root if root and root != info.get("home_namespace_id") else None
    folder = link
    if link.startswith("https://"):
        meta = await _dropbox(
            http,
            f"{DROPBOX_API}/2/sharing/get_shared_link_metadata",
            headers=auth | _path_root(root),
            json={"url": link},
        )
        if meta.get(".tag") != "folder" or not meta.get("path_lower"):
            raise RelayError(
                400, "Il link non è una cartella del Dropbox di chi ha autorizzato: usa il percorso"
            )
        folder = meta["path_lower"]
    folder = "/" + folder.strip("/")
    if len(folder) > 100 or ".." in folder.split("/"):
        raise RelayError(400, "Cartella Dropbox non valida (al massimo 100 caratteri)")
    value = {"secret": app_secret, "refresh": tokens["refresh_token"], "root": root}
    return json.dumps(value), folder


async def dropbox_headers(http: httpx.AsyncClient, key: ApiKey, value: str) -> dict[str, str]:
    """Token di Dropbox dal refresh token, riusato finché non scade."""
    try:
        stored = json.loads(value)
    except ValueError as exc:
        raise RelayError(500, f"La chiave «{key.name}» non è stata collegata a Dropbox") from exc
    version = key.updated_at.isoformat()
    cached = _dropbox_tokens.get(str(key.id))
    if not (cached and cached[0] == version and cached[2] > time.time() + 300):
        body = await _dropbox(
            http,
            f"{DROPBOX_API}/oauth2/token",
            data={
                "grant_type": "refresh_token",
                "refresh_token": stored["refresh"],
                "client_id": key.client_id or "",
                "client_secret": stored["secret"],
            },
        )
        cached = (version, body["access_token"], time.time() + int(body.get("expires_in", 14400)))
        _dropbox_tokens[str(key.id)] = cached
    return {"authorization": f"Bearer {cached[1]}"} | _path_root(stored.get("root"))


def dropbox_arg(key: ApiKey, raw: str | None) -> str:
    """L'app nomina solo il file: Argo lo mette nella cartella della chiave, mai altrove."""
    try:
        arg = json.loads(raw or "")
        name = str(arg.get("path", "")).lstrip("/")
    except (ValueError, AttributeError) as exc:
        raise RelayError(400, "Per Dropbox: Dropbox-API-Arg con path = nome del file") from exc
    if not name or "/" in name or "\\" in name or name in (".", ".."):
        raise RelayError(403, "Per Dropbox si indica solo il nome del file, senza cartelle")
    arg["path"] = f"{key.tenant_id}/{name}"
    return json.dumps(arg)
