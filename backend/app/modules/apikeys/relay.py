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
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import secrets
from app.core.config import Settings
from app.modules.apikeys.models import ApiKey

logger = logging.getLogger(__name__)

UPSTREAMS = {
    "claude": "https://api.anthropic.com",
    "openai": "https://api.openai.com",
    "enablebanking": "https://api.enablebanking.com",
}
MAX_BODY = 30 * 1024 * 1024  # Whisper accetta audio fino a 25 MB
TIMEOUT = httpx.Timeout(600, connect=10)  # risposte lunghe di Claude, trascrizioni
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
# Mai verso il servizio esterno: credenziali e cookie di chi chiama, intestazioni dei proxy.
DROP_REQUEST = {
    "host", "authorization", "x-api-key", "cookie", "content-length", "connection",
    "keep-alive", "te", "upgrade", "transfer-encoding", "via", "forwarded", "x-real-ip",
}  # fmt: skip
DROP_RESPONSE = {"connection", "keep-alive", "transfer-encoding", "set-cookie"}


class RelayError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


async def caller(http: httpx.AsyncClient, settings: Settings, authorization: str | None) -> dict:
    """Chi chiama, secondo Keycloak. Il token falso, scaduto o di un account chiuso non passa."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise RelayError(401, "Serve il token del login Argo")
    url = (
        f"{settings.keycloak_url}/realms/{settings.keycloak_realm}/protocol/openid-connect/userinfo"
    )
    try:
        r = await http.get(url, headers={"Authorization": authorization})
    except httpx.HTTPError as exc:
        raise RelayError(502, "Login Argo non raggiungibile") from exc
    if r.status_code in (401, 403):
        raise RelayError(401, "Token non valido o scaduto: accedi di nuovo")
    if r.status_code != 200:
        raise RelayError(502, "Login Argo non raggiungibile")
    return r.json()


async def key_for(db: AsyncSession, settings: Settings, provider: str, app: str) -> ApiKey:
    rows = await db.scalars(select(ApiKey).where(ApiKey.provider == provider).order_by(ApiKey.name))
    key = next((k for k in rows if app in k.used_by), None)
    if key is None:
        raise RelayError(
            403, f"Nessuna chiave {provider} è assegnata all'app {app} (pagina Chiavi)"
        )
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


def credentials(settings: Settings, key: ApiKey) -> dict[str, str]:
    value = secrets.decrypt(settings, key.ciphertext)
    if key.provider == "claude":
        return {"x-api-key": value}
    if key.provider == "openai":
        return {"authorization": f"Bearer {value}"}
    try:
        return {"authorization": f"Bearer {enable_banking_jwt(value, key.client_id or '')}"}
    except ValueError as exc:
        raise RelayError(500, f"La chiave «{key.name}» non è una chiave privata valida") from exc


async def authorize(
    http: httpx.AsyncClient,
    db: AsyncSession,
    settings: Settings,
    *,
    app: str,
    provider: str,
    authorization: str | None,
) -> tuple[str, ApiKey]:
    """Chi chiama e con quale chiave; prima di leggere il corpo della richiesta."""
    if provider not in UPSTREAMS or not SLUG.match(app):
        raise RelayError(404, "Servizio sconosciuto")
    user = await caller(http, settings, authorization)
    who = user.get("email") or user.get("preferred_username") or user.get("sub")
    if f"app-{app}" not in (user.get("groups") or []):
        logger.info("ponte negato: %s non ha l'app %s", who, app)
        raise RelayError(403, f"Non hai accesso all'app {app}")
    return who, await key_for(db, settings, provider, app)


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
) -> httpx.Response:
    """Richiesta al servizio con la chiave al posto del token; risposta in streaming."""
    try:
        auth = credentials(settings, key)
    except secrets.SecretsError as exc:
        raise RelayError(500, "Chiave non leggibile: ARGO_SECRETS_KEY") from exc
    forward = {
        k: v for k, v in headers.items()
        if k not in DROP_REQUEST and not k.startswith(("x-forwarded-", "x-auth-request-"))
    }  # fmt: skip
    url = f"{UPSTREAMS[key.provider]}/{path}" + (f"?{query}" if query else "")
    request = http.build_request(method, url, headers=forward | auth, content=body, timeout=TIMEOUT)
    try:
        return await http.send(request, stream=True)
    except httpx.HTTPError as exc:
        raise RelayError(502, f"{key.provider} non raggiungibile") from exc


def response_headers(response: httpx.Response) -> dict[str, str]:
    return {k: v for k, v in response.headers.items() if k.lower() not in DROP_RESPONSE}
