---
title: "Portal 'Esci' showed 'Non riesco a leggere le tue app': browser served index.html from heuristic cache, fetch followed the login redirect cross-origin"
author: Mattia
date: 2026-12-09
branch: main
cost: { minutes: 2, tokens: 52346 }
id: l-9494f503
scope: repo
status: active
src: agent
touches:
  - deploy/proxy/portal/index.html
---

## Decided
- `deploy/proxy/Caddyfile` (argo_portal): portal files get `Cache-Control: no-cache`. Caddy's file_server
  sends only ETag/Last-Modified, so after `/oauth2/sign_out?rd=/` the browser reused the cached
  portal page without going through forward_auth (no login shown).
- `deploy/proxy/portal/index.html`: `/api/portal/apps` is fetched with `redirect: 'manual'`; an
  `opaqueredirect` (no session: forward_auth answers 302 to /oauth2/start) counts as 401 and the page
  reloads, which lands on the login. Before, fetch followed the redirect to login.safetia.it, CORS
  failed and the generic "Non riesco a leggere le tue app" appeared.
## Watch out
- The Caddyfile change needs `docker compose up -d` in `deploy/proxy` on the VPS; index.html is picked
  up by the git checkout of the deploy (directory bind mount).
