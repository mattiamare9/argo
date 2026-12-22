import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict

Status = Literal["ACTIVE", "INACTIVE"]


class EmployeeRecord(BaseModel):
    """Un dipendente come lo descrive la fonte ufficiale, già normalizzato."""

    employee_id: str
    email: str
    first_name: str
    last_name: str
    status: Status


class ChangeKind(StrEnum):
    CREATED = "created"
    UPDATED = "updated"  # solo anagrafica (email, nome)
    DEACTIVATED = "deactivated"
    REACTIVATED = "reactivated"
    # Stesso account, nome diverso, mentre ha un accesso: forse riassegnato a un'altra persona.
    RENAMED = "renamed"
    UNCHANGED = "unchanged"


@dataclass(frozen=True)
class PlannedChange:
    record: EmployeeRecord
    kind: ChangeKind
    profile_changed: bool  # anche un (de)attivazione può portare un cambio di email o nome


@dataclass(frozen=True)
class AppliedChange:
    employee_id: str
    kind: ChangeKind
    status: Status
    profile_changed: bool
    email: str
    first_name: str
    last_name: str
    had_access: bool = False  # accesso Argo vivo prima del cambio


class EmployeeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    employee_id: str
    email: str
    first_name: str
    last_name: str
    status: Status
    source: str
    status_changed_at: datetime
    created_at: datetime
    access: Literal["none", "granted", "review", "own"]
    own_account: str | None
    name_review_from: str | None
    roles: list[str]
    role_state: Literal["unset", "none", "set"]


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    name: str


class RolesIn(BaseModel):
    """Oggi la dashboard ne manda al più uno; lista vuota = "Nessun ruolo"."""

    model_config = ConfigDict(extra="forbid")

    roles: list[str]


class EmployeePage(BaseModel):
    items: list[EmployeeOut]
    total: int
    page: int
    page_size: int
