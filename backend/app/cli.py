"""Comandi di amministrazione. Uso: uv run python -m app.cli <comando> --help"""

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import get_settings
from app.db.session import create_engine
from app.modules import employees
from app.modules.applications.schemas import ApplicationCreate, ApplicationUpdate
from app.modules.applications.service import (
    create as create_application,
)
from app.modules.applications.service import (
    list_applications,
)
from app.modules.applications.service import (
    update as update_application,
)
from app.modules.identity import (
    IdentityProvider,
    IdentityUser,
    build_identity_provider,
)
from app.modules.synchronization import create_agent


async def bootstrap_admin(provider: IdentityProvider, user: IdentityUser) -> None:
    """Primo amministratore: crea l'utente, assegna iam-admin, invia l'email per la passkey."""
    await provider.ensure_user(user)
    await provider.grant_role(user.employee_id, "iam-admin")
    await provider.send_enrollment(user.employee_id)


async def _run_bootstrap(args: argparse.Namespace) -> None:
    async with httpx.AsyncClient(timeout=10) as http:
        provider = build_identity_provider(get_settings(), http)
        user = IdentityUser(args.employee_id, args.email, args.first_name, args.last_name)
        await bootstrap_admin(provider, user)
    print(f"Creato {args.employee_id}: email di registrazione passkey inviata a {args.email}")


async def _run_create_agent(args: argparse.Namespace) -> None:
    engine = create_engine(get_settings().database_url)
    async with async_sessionmaker(engine)() as db:
        key = await create_agent(db, args.name)
    await engine.dispose()
    print(f"Agent {args.name} creato. Chiave API (mostrata solo ora):\n{key}")


async def import_access(db, settings, data: dict[str, Any]) -> list[str]:
    """App interne con i ruoli ammessi e ruolo di ogni persona (per email). Ripetibile.

    Formato: {"apps": [{"slug", "name", "url"?, "roles": [...]}], "people": {email: [ruoli]}}
    Le app già presenti cambiano solo i ruoli; le persone non trovate sono solo segnalate.
    """
    report = []
    existing = {a.slug: a for a in await list_applications(db, settings)}
    for app in data.get("apps", []):
        if app["slug"] in existing:
            await update_application(
                db,
                settings,
                existing[app["slug"]].id,
                ApplicationUpdate(roles=app["roles"]),
                actor="cli",
            )
            report.append(f"app {app['slug']}: ruoli aggiornati")
        else:
            config = {"url": app["url"]} if app.get("url") else {}
            await create_application(
                db,
                settings,
                ApplicationCreate(
                    slug=app["slug"],
                    name=app["name"],
                    connector="sso",
                    config=config,
                    roles=app["roles"],
                ),
                actor="cli",
            )
            report.append(f"app {app['slug']}: creata")
    for email, roles in data.get("people", {}).items():
        found = await employees.list_employees(db, search=email.lower(), page_size=10)
        match = [p for p in found.items if p.email == email.lower()]
        if not match:
            report.append(f"persona {email}: non trovata in Argo, saltata")
            continue
        await employees.set_roles(db, match[0].employee_id, roles, actor="user:cli")
        report.append(f"persona {match[0].employee_id}: {', '.join(roles) or 'nessun ruolo'}")
    await db.commit()
    return report


async def _run_import_access(data: dict[str, Any]) -> None:
    settings = get_settings()
    engine = create_engine(settings.database_url)
    async with async_sessionmaker(engine, expire_on_commit=False)() as db:
        report = await import_access(db, settings, data)
    await engine.dispose()
    print("\n".join(report))


async def _run_make_admin(args: argparse.Namespace) -> None:
    async with httpx.AsyncClient(timeout=10) as http:
        provider = build_identity_provider(get_settings(), http)
        await provider.grant_role(args.employee_id, "iam-admin")
    print(f"{args.employee_id} è amministratore di Argo (vale dal prossimo accesso)")


async def _run_link_account(args: argparse.Namespace) -> None:
    settings = get_settings()
    async with httpx.AsyncClient(timeout=10) as http:
        if await build_identity_provider(settings, http).current_roles(args.account) is None:
            raise SystemExit(f"Account {args.account} inesistente o disattivato: nulla di fatto")
    engine = create_engine(settings.database_url)
    async with async_sessionmaker(engine)() as db:
        await employees.link_own_account(db, args.employee_id, args.account, actor="user:cli")
        await db.commit()
    await engine.dispose()
    print(f"{args.employee_id} usa l'account {args.account}: tutte le app, nessun invito")


def main() -> None:
    parser = argparse.ArgumentParser(prog="app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    boot = commands.add_parser("bootstrap-admin", help="crea il primo amministratore")
    boot.add_argument("--employee-id", required=True)
    boot.add_argument("--email", required=True)
    boot.add_argument("--first-name", required=True)
    boot.add_argument("--last-name", required=True)
    agent = commands.add_parser("create-agent", help="crea un Sync Agent e la sua chiave API")
    agent.add_argument("--name", required=True)
    access = commands.add_parser("import-access", help="importa app interne e ruoli da JSON")
    access.add_argument("file")
    admin = commands.add_parser("make-admin", help="rende amministratore un utente già invitato")
    admin.add_argument("--employee-id", required=True)
    link = commands.add_parser("link-account", help="collega una persona a un account già suo")
    link.add_argument("--employee-id", required=True)
    link.add_argument("--account", required=True, help="nome utente in Keycloak")
    args = parser.parse_args()
    if args.command == "bootstrap-admin":
        asyncio.run(_run_bootstrap(args))
    elif args.command == "create-agent":
        asyncio.run(_run_create_agent(args))
    elif args.command == "import-access":
        asyncio.run(_run_import_access(json.loads(Path(args.file).read_text(encoding="utf-8"))))
    elif args.command == "make-admin":
        asyncio.run(_run_make_admin(args))
    elif args.command == "link-account":
        asyncio.run(_run_link_account(args))


if __name__ == "__main__":
    main()
