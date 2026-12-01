"""Sessioni della dashboard (BFF OIDC). Interfaccia pubblica per gli altri moduli."""

from app.modules.sessions.bearer import BearerRefused, bearer_claims
from app.modules.sessions.dependencies import (
    current_user,
    require_confirmation,
    require_csrf,
    require_role,
)
from app.modules.sessions.service import CurrentUser, revoke_for_subject, revoke_for_username

__all__ = [
    "BearerRefused",
    "CurrentUser",
    "bearer_claims",
    "current_user",
    "require_confirmation",
    "require_csrf",
    "require_role",
    "revoke_for_subject",
    "revoke_for_username",
]
