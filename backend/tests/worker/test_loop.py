"""Ciclo del worker: a ogni battito riallinea anche i gruppi delle app."""

import asyncio
from contextlib import asynccontextmanager

from app.worker import __main__ as worker


async def test_ogni_battito_riallinea_i_gruppi(monkeypatch) -> None:
    chiamate: list[str] = []
    stop = asyncio.Event()

    @asynccontextmanager
    async def sessione():
        yield object()

    async def beat(_db, _id):
        chiamate.append("beat")

    async def reconcile(_db, **_k):
        chiamate.append("reconcile")
        return 0

    async def run_once(_db, _handlers):
        stop.set()  # un solo giro
        return True

    class Motore:
        async def dispose(self):
            pass

    monkeypatch.setattr(worker, "create_engine", lambda _url: Motore())
    monkeypatch.setattr(worker, "async_sessionmaker", lambda *_a, **_k: sessione)
    monkeypatch.setattr(worker, "build_identity_provider", lambda *_a: None)
    monkeypatch.setattr(worker.provisioning, "build_handlers", lambda *_a: {})
    monkeypatch.setattr(worker.provisioning, "reconcile_app_groups", reconcile)
    monkeypatch.setattr(worker.jobs, "beat", beat)
    monkeypatch.setattr(worker.jobs, "run_once", run_once)
    await worker.run(stop)
    assert chiamate == ["beat", "reconcile"]
