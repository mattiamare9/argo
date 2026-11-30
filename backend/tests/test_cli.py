from app.cli import bootstrap_admin
from app.modules.identity import IdentityUser


class RecordingProvider:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    async def ensure_user(self, user: IdentityUser) -> None:
        self.calls.append(("ensure_user", user.employee_id, user.email))

    async def grant_role(self, employee_id: str, role: str) -> None:
        self.calls.append(("grant_role", employee_id, role))

    async def send_enrollment(self, employee_id: str) -> None:
        self.calls.append(("send_enrollment", employee_id))


async def test_bootstrap_admin_creates_user_grants_role_and_sends_passkey_email() -> None:
    provider = RecordingProvider()
    await bootstrap_admin(provider, IdentityUser("ADMIN", "dev@example.com", "Dev", "Argo"))
    assert provider.calls == [
        ("ensure_user", "ADMIN", "dev@example.com"),
        ("grant_role", "ADMIN", "iam-admin"),
        ("send_enrollment", "ADMIN"),
    ]


async def test_import_access_creates_apps_and_sets_roles(session) -> None:
    from app.cli import import_access
    from app.core.config import Settings
    from app.modules import applications, employees
    from tests.provisioning.test_lifecycle import sync

    await sync(session, ("E001", "ACTIVE"))
    data = {
        "apps": [
            {"slug": "appunti", "name": "Appunti", "url": "https://a.it", "roles": ["esterni"]}
        ],
        "people": {"E001@example.com": ["esterni"], "nessuno@example.com": ["admin"]},
    }
    report = await import_access(session, Settings(database_url="x"), data)
    assert report == [
        "app appunti: creata",
        "persona E001: esterni",
        "persona nessuno@example.com: non trovata in Argo, saltata",
    ]
    data["apps"][0]["roles"] = ["esterni", "vendite"]
    assert (await import_access(session, Settings(database_url="x"), data))[0] == (
        "app appunti: ruoli aggiornati"
    )
    (app,) = await applications.list_enabled(session)
    assert (app.connector, app.config, app.roles) == (
        "sso",
        {"url": "https://a.it"},
        ["esterni", "vendite"],
    )
    assert (await employees.get(session, "E001")).roles == ["esterni"]
