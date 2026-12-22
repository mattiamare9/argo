"""Pubblicazione delle app interne statiche: regole sui file (site.py) e API."""

import io
import os
import stat
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from app.core.config import Settings
from app.modules.applications import site
from app.modules.audit.models import AuditEvent
from app.modules.sessions.models import UserSession

CSRF = {"X-Argo-CSRF": "1"}


def make_zip(path: Path, files: dict[str, bytes], links: dict[str, str] | None = None) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
        for name, target in (links or {}).items():
            info = zipfile.ZipInfo(name)
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(info, target)
    return path


def publish(root: Path, upload: Path, name: str = "app.zip", slug: str = "appunti"):
    return site.publish(root, slug, upload, name, actor="giorgio")


# --- regole sui file ---


def test_zip_with_top_folder_goes_online(tmp_path: Path) -> None:
    root = tmp_path / "apps"
    upload = make_zip(
        tmp_path / "a.zip",
        {"appunti/index.html": b"<h1>v1</h1>", "appunti/js/app.js": b"1", "__MACOSX/x": b""},
    )
    release = publish(root, upload)
    assert (root / "appunti").is_symlink()
    assert not os.readlink(root / "appunti").startswith("/")  # relativo: vale nel proxy
    assert (root / "appunti" / "index.html").read_bytes() == b"<h1>v1</h1>"
    assert (root / "appunti" / "js" / "app.js").exists()
    assert release.files == 2 and release.published_by == "giorgio"
    found = site.status(root, "appunti")
    assert found.source == "argo" and found.current == release and found.previous is None


def test_single_html_becomes_index(tmp_path: Path) -> None:
    upload = tmp_path / "Mia App.html"
    upload.write_bytes(b"<p>ciao</p>")
    publish(tmp_path, upload, "Mia App.html")
    assert (tmp_path / "appunti" / "index.html").read_bytes() == b"<p>ciao</p>"


@pytest.mark.parametrize(
    ("files", "links", "message"),
    [
        ({"../fuori.html": b"x", "index.html": b"x"}, None, "percorso non ammesso"),
        ({"/etc/passwd": b"x", "index.html": b"x"}, None, "percorso non ammesso"),
        ({"C:/x.html": b"x", "index.html": b"x"}, None, "percorso non ammesso"),
        ({"index.html": b"x"}, {"link": "/etc/passwd"}, "collegamento"),
        ({"pagina.html": b"x"}, None, "manca index.html"),
        ({}, None, "vuoto"),
    ],
)
def test_dangerous_or_incomplete_zip_is_refused(tmp_path, files, links, message) -> None:
    root = tmp_path / "apps"
    upload = make_zip(tmp_path / "a.zip", files, links)
    with pytest.raises(site.SiteError, match=message):
        publish(root, upload)
    assert not (root / "appunti").exists()
    assert not (tmp_path / "fuori.html").exists()
    leftovers = [p.name for p in (root / ".releases" / "appunti").iterdir()]
    assert leftovers == [".lock"]  # niente versioni a metà


def test_not_a_zip_and_wrong_type(tmp_path: Path) -> None:
    fake = tmp_path / "a.zip"
    fake.write_bytes(b"non sono uno zip")
    with pytest.raises(site.SiteError, match="non è uno zip"):
        publish(tmp_path, fake)
    with pytest.raises(site.SiteError, match=r"\.zip oppure"):
        publish(tmp_path, fake, "programma.exe")


def test_too_many_bytes_when_extracted(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(site, "MAX_EXTRACTED", 10)
    upload = make_zip(tmp_path / "a.zip", {"index.html": b"x" * 100})
    with pytest.raises(site.SiteError, match="supera"):
        publish(tmp_path / "apps", upload)


def test_keeps_two_versions_and_rollback_toggles(tmp_path: Path) -> None:
    root = tmp_path / "apps"
    versions = []
    for n in range(3):
        upload = make_zip(tmp_path / f"v{n}.zip", {"index.html": f"v{n}".encode()})
        versions.append(publish(root, upload))
    found = site.status(root, "appunti")
    assert found.current.id == versions[2].id and found.previous.id == versions[1].id
    kept = sorted(p.name for p in (root / ".releases" / "appunti").iterdir() if p.is_dir())
    assert kept == sorted([versions[1].id, versions[2].id])

    assert site.rollback(root, "appunti").id == versions[1].id
    assert (root / "appunti" / "index.html").read_text() == "v1"
    assert site.status(root, "appunti").previous.id == versions[2].id  # si può tornare avanti
    site.rollback(root, "appunti")
    assert (root / "appunti" / "index.html").read_text() == "v2"


def test_rollback_without_previous(tmp_path: Path) -> None:
    with pytest.raises(site.SiteError, match="precedente"):
        site.rollback(tmp_path, "appunti")


def test_folder_published_elsewhere_is_left_alone(tmp_path: Path) -> None:
    """segnaletica arriva dal CI di pev-app: Argo non la sovrascrive."""
    (tmp_path / "segnaletica").mkdir()
    (tmp_path / "segnaletica" / "index.html").write_text("dal CI")
    upload = make_zip(tmp_path / "a.zip", {"index.html": b"mia"})
    assert site.status(tmp_path, "segnaletica").source == "external"
    with pytest.raises(site.ExternalSite):
        publish(tmp_path, upload, slug="segnaletica")
    assert (tmp_path / "segnaletica" / "index.html").read_text() == "dal CI"


# --- API ---


@pytest.fixture
def apps_dir(api, tmp_path: Path) -> Path:
    root = tmp_path / "apps"
    api._transport.app.state.settings = Settings(
        database_url="x", apps_dir=root, apps_parent_domain="safetia.it"
    )
    return root


async def confirm(session, minutes_ago: float = 1) -> None:
    row = await session.scalar(select(UserSession).where(UserSession.username == "tester"))
    row.authenticated_at = datetime.now(UTC) - timedelta(minutes=minutes_ago)
    await session.flush()


async def internal_app(api, login_as, slug: str = "appunti") -> str:
    await login_as(api, "iam-admin", username="admin")
    created = await api.post(
        "/api/applications",
        json={"slug": slug, "name": slug.title(), "connector": "sso"},
        headers=CSRF,
    )
    return created.json()["id"]


def zip_bytes(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


async def test_owner_publishes_with_passkey_and_rolls_back(
    api, session, login_as, apps_dir
) -> None:
    app_id = await internal_app(api, login_as)
    await login_as(api, "iam-owner")
    url = f"/api/applications/{app_id}/site"
    assert (await api.get(url)).json() == {
        "configured": True, "source": "none", "current": None, "previous": None,
    }  # fmt: skip
    body = zip_bytes({"index.html": b"v1"})
    refused = await api.put(url, params={"filename": "a.zip"}, content=body, headers=CSRF)
    assert refused.status_code == 403  # manca la conferma con passkey
    await confirm(session)
    first = await api.put(url, params={"filename": "a.zip"}, content=body, headers=CSRF)
    assert first.status_code == 200, first.text
    assert first.json()["current"]["published_by"] == "tester"
    second = await api.put(
        url, params={"filename": "b.zip"}, content=zip_bytes({"index.html": b"v2"}), headers=CSRF
    )
    assert second.json()["previous"]["filename"] == "a.zip"
    assert (apps_dir / "appunti" / "index.html").read_bytes() == b"v2"

    back = await api.post(f"{url}/rollback", headers=CSRF)
    assert back.json()["current"]["filename"] == "a.zip"
    assert (apps_dir / "appunti" / "index.html").read_bytes() == b"v1"
    assert list((apps_dir / ".uploads").iterdir()) == []  # file temporanei tolti

    apps = (await api.get("/api/applications")).json()
    assert apps[0]["config"]["url"] == "https://appunti.safetia.it"  # impostato alla prima
    actions = list(
        await session.scalars(
            select(AuditEvent.action).where(AuditEvent.action.like("application.site.%"))
        )
    )
    assert sorted(actions) == [
        "application.site.publish", "application.site.publish", "application.site.rollback",
    ]  # fmt: skip


async def test_bad_upload_messages(api, session, login_as, apps_dir, monkeypatch) -> None:
    app_id = await internal_app(api, login_as)
    await login_as(api, "iam-admin")
    await confirm(session)
    url = f"/api/applications/{app_id}/site"
    missing = await api.put(
        url, params={"filename": "a.zip"}, content=zip_bytes({"x.html": b"x"}), headers=CSRF
    )
    assert missing.status_code == 422
    assert "manca index.html" in missing.json()["detail"]
    monkeypatch.setattr(site, "MAX_UPLOAD", 10)
    big = await api.put(url, params={"filename": "a.html"}, content=b"x" * 50, headers=CSRF)
    assert big.status_code == 413


async def test_only_internal_apps_and_dashboard_roles(api, session, login_as, apps_dir) -> None:
    await login_as(api, "iam-admin", username="admin")
    manual = await api.post(
        "/api/applications",
        json={"slug": "fatture", "name": "Fatture", "connector": "manual"},
        headers=CSRF,
    )
    assert (await api.get(f"/api/applications/{manual.json()['id']}/site")).status_code == 422
    await login_as(api)  # nessun ruolo della dashboard
    assert (await api.get(f"/api/applications/{manual.json()['id']}/site")).status_code == 403


async def test_not_configured(api, login_as) -> None:
    app_id = await internal_app(api, login_as)
    assert (await api.get(f"/api/applications/{app_id}/site")).json()["configured"] is False


async def test_domain_shown_before_and_after_url(api, login_as, apps_dir) -> None:
    app_id = await internal_app(api, login_as)
    manual = {"slug": "fatture", "name": "Fatture", "connector": "manual"}
    await api.post("/api/applications", json=manual, headers=CSRF)
    apps = {a["slug"]: a for a in (await api.get("/api/applications")).json()}
    assert apps["appunti"]["domain"] == "appunti.safetia.it"
    assert apps["fatture"]["domain"] is None
    patched = await api.patch(
        f"/api/applications/{app_id}",
        json={"config": {"url": "https://note.safetia.it/x"}},
        headers=CSRF,
    )
    assert patched.json()["domain"] == "note.safetia.it"


async def test_tls_ok_only_for_known_internal_apps(api, login_as, apps_dir) -> None:
    await internal_app(api, login_as)
    ok = "/api/portal/tls-ok"
    assert (await api.get(ok, params={"domain": "appunti.safetia.it"})).status_code == 200
    assert (await api.get(ok, params={"domain": "APPUNTI.safetia.it"})).status_code == 200
    for domain in ("altro.safetia.it", "appunti.evil.it", "x.appunti.safetia.it", "safetia.it"):
        assert (await api.get(ok, params={"domain": domain})).status_code == 404, domain
