import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ApiKeyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    value: str = Field(min_length=1, max_length=10_000)
    description: str = Field(default="", max_length=1000)
    used_by: list[str] = Field(default_factory=list)


class ApiKeyUpdate(BaseModel):
    """Campi assenti = invariati. `value` presente = chiave sostituita."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    value: str | None = Field(default=None, min_length=1, max_length=10_000)
    description: str | None = Field(default=None, max_length=1000)
    used_by: list[str] | None = None


class ApiKeyOut(BaseModel):
    """Il valore non esce mai qui: solo con "Mostra" (reveal) e una conferma recente."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    hint: str
    used_by: list[str]
    updated_at: datetime
    updated_by: str
