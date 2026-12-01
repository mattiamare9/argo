from typing import Any

import httpx

from app.core.config import Settings


class BearerRefused(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


async def bearer_claims(
    http: httpx.AsyncClient, settings: Settings, authorization: str | None
) -> dict[str, Any]:
    """Chi chiama con un token Keycloak (app interne, programmi .exe): lo verifica Keycloak.

    userinfo controlla firma, scadenza, sessione e account ancora attivo; restituisce anche i
    gruppi app-<slug>. Funziona dall'URL interno perché KC_HOSTNAME fissa l'issuer.
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        raise BearerRefused(401, "Serve il token del login Argo")
    realm = f"{settings.keycloak_url}/realms/{settings.keycloak_realm}"
    try:
        r = await http.get(
            f"{realm}/protocol/openid-connect/userinfo", headers={"Authorization": authorization}
        )
    except httpx.HTTPError as exc:
        raise BearerRefused(502, "Login Argo non raggiungibile") from exc
    if r.status_code in (401, 403):
        raise BearerRefused(401, "Token non valido o scaduto: accedi di nuovo")
    if r.status_code != 200:
        raise BearerRefused(502, "Login Argo non raggiungibile")
    return r.json()
