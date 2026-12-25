"""Riporta "Usata da" delle chiavi a quello scritto in un JSON (stdin): [{"id", "used_by"}, …].

Le chiavi non elencate, i segreti e gli altri campi non si toccano; ogni modifica va nel registro.
Uso e file di ripristino: docs/adr/024-eduplan-e-odoo-solo-dai-servizi.md
"""

import asyncio
import json
import sys
import uuid

import app.main  # noqa: F401  (carica tutti i modelli)
from app.core.config import Settings
from app.modules.apikeys import service
from app.modules.apikeys.models import ApiKey
from app.modules.apikeys.schemas import ApiKeyUpdate
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine


async def main() -> None:
    settings = Settings()
    engine = create_async_engine(settings.database_url)
    async with AsyncSession(engine, expire_on_commit=False) as db:
        for voce in json.load(sys.stdin):
            key = await db.get(ApiKey, uuid.UUID(voce["id"]))
            if key is None:
                print("MANCA ", voce["id"])
            elif sorted(key.used_by) != sorted(voce["used_by"]):
                prima = key.used_by
                await service.update(
                    db,
                    settings,
                    key.id,
                    ApiKeyUpdate(used_by=voce["used_by"]),
                    actor="assegnazioni.py",
                )
                print(key.provider, prima, "->", sorted(voce["used_by"]))
    await engine.dispose()


asyncio.run(main())
