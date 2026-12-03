from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurazione da variabili d'ambiente ARGO_* (o file .env in sviluppo)."""

    model_config = SettingsConfigDict(env_prefix="ARGO_", env_file=".env", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    database_url: str
    log_level: str = "INFO"

    # URL pubblico da cui il browser raggiunge la dashboard (redirect OIDC, cookie).
    public_url: str = "http://localhost:5173"

    # "localhost", non 127.0.0.1: WebAuthn non accetta indirizzi IP come RP ID.
    keycloak_url: str = "http://localhost:8080"
    # In produzione il browser raggiunge Keycloak su un URL pubblico diverso da quello interno
    # (deploy/compose.prod.yaml): issuer e redirect usano quello pubblico.
    keycloak_public_url: str | None = None
    keycloak_realm: str = "argo"
    # Service account per l'Admin API (modulo identity).
    keycloak_backend_client_id: str = "argo-backend"
    keycloak_backend_client_secret: SecretStr | None = None
    # Client OIDC della dashboard (modulo sessions).
    oidc_client_id: str = "argo-dashboard"
    oidc_client_secret: SecretStr | None = None

    # Chiave Fernet (base64 di 32 byte) che cifra i segreti delle applicazioni.
    secrets_key: SecretStr | None = None

    # App interne statiche caricate dalla dashboard (modulo applications, site.py): cartella
    # condivisa col proxy (che la serve su <slug>.<apps_parent_domain>). Senza: caricamento spento.
    apps_dir: Path | None = None
    apps_parent_domain: str | None = None
    # Portale delle app (app.<dominio>): link "Le tue app" nella dashboard.
    portal_url: str | None = None

    # Uno snapshot con almeno questo numero di disattivazioni attende conferma (ADR-020).
    mass_deactivation_threshold: int = 3

    # Limiti per IP al minuto (app/core/ratelimit.py).
    ratelimit_enabled: bool = True
    ratelimit_auth_per_minute: int = 20
    ratelimit_agent_per_minute: int = 30

    @property
    def oidc_issuer(self) -> str:
        return f"{self.keycloak_public_url or self.keycloak_url}/realms/{self.keycloak_realm}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
