"""Portale app.safetia.it: ognuno vede solo le app interne che può aprire."""

import httpx

from app.modules.applications import Application


def userinfo(request: httpx.Request) -> httpx.Response:
    if request.headers.get("authorization") == "Bearer mario":
        groups = ["app-segnaletica", "app-spenta", "app-fatture"]
        return httpx.Response(
            200, json={"name": "Mario Rossi", "email": "m@x.it", "groups": groups}
        )
    if request.headers.get("authorization") == "Bearer capo":
        return httpx.Response(200, json={"name": "Capo", "groups": [], "roles": ["iam-admin"]})
    return httpx.Response(401)


async def test_portal_lists_only_my_enabled_internal_apps(api, session) -> None:
    api._transport.app.state.http = httpx.AsyncClient(transport=httpx.MockTransport(userinfo))
    url = {
        "url": "https://segnaletica.safetia.it",
        "apk_url": "https://segnaletica.safetia.it/android/",
    }
    session.add_all(
        [
            Application(slug="segnaletica", name="Segnaletica", connector="sso", config=url),
            Application(slug="sopralluogo", name="Sopralluogo", connector="sso", config={}),
            Application(slug="spenta", name="Spenta", connector="sso", config={}, enabled=False),
            Application(slug="fatture", name="Fatture", connector="manual", config={}),
        ]
    )
    await session.flush()

    assert (await api.get("/api/portal/apps")).status_code == 401
    assert (
        await api.get("/api/portal/apps", headers={"Authorization": "Bearer x"})
    ).status_code == 401
    r = await api.get("/api/portal/apps", headers={"Authorization": "Bearer mario"})
    assert r.json() == {
        "name": "Mario Rossi",
        "email": "m@x.it",
        "apps": [
            {
                "slug": "segnaletica",
                "name": "Segnaletica",
                "url": "https://segnaletica.safetia.it",
                "apk_url": "https://segnaletica.safetia.it/android/",
                "sempre_attiva": False,
            }
        ],
    }


async def test_portal_shows_argo_to_whoever_manages_access(api) -> None:
    api._transport.app.state.http = httpx.AsyncClient(transport=httpx.MockTransport(userinfo))
    r = await api.get("/api/portal/apps", headers={"Authorization": "Bearer capo"})
    assert r.status_code == 200, r.text
    (card,) = r.json()["apps"]
    assert (card["slug"], card["url"]) == ("argo", api._transport.app.state.settings.public_url)
