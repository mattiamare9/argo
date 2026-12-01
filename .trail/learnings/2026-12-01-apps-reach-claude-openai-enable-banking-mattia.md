---
title: "Apps reach Claude/OpenAI/Enable Banking through Argo's relay; the caller's Keycloak token is checked with userinfo"
author: Mattia
date: 2026-12-01
branch: main
cost: { minutes: 15, tokens: 136093 }
id: l-d3a54136
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/service.py
  - backend/app/modules/apikeys/relay.py
  - backend/tests/test_relay.py
---

## Decided
- Keys never leave the VPS: `/api/relay/<app>/<provider>/<path>` (`backend/app/modules/apikeys/relay.py`)
  adds the credential (Claude `x-api-key`, OpenAI Bearer, Enable Banking RS256 JWT with kid =
  application id, signed per call). The key is the one with `provider` set and the app in `used_by`.
- Caller auth = Bearer Keycloak token, validated by calling Keycloak userinfo (signature, expiry,
  session and account still alive) instead of JWKS code; then `app-<app>` must be in `groups`.
  The dashboard cookie is ignored on purpose. Token checked before the body is read (30 MB cap).
- Webapps: Caddy snippet `argo_login <slug>` (it now takes the slug, not the group) maps
  `/argo-api/*` of the app's own domain to the relay and puts oauth2-proxy's access token in
  Authorization (`OAUTH2_PROXY_PASS_ACCESS_TOKEN`, cookie refresh 4m < 5m token life). Same origin:
  no CORS, no key in the page. Exes: `ArgoLogin.AccessToken(app)`.
## Watch out
- Keycloak userinfo via the internal URL only works because KC_HOSTNAME fixes the issuer.
- httpx MockTransport responses must use `stream=httpx.ByteStream(...)` or `aiter_raw` fails.
