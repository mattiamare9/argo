---
title: "App uploads: /srv/apps/<slug> is a relative symlink swapped atomically; proxy catch-all uses {labels.2} and on_demand_tls ask via http://argo"
author: Mattia
date: 2026-12-03
branch: main
cost: { minutes: 51, tokens: 240477 }
id: l-5d46ca0d
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/service.py
  - backend/tests/test_apikeys.py
  - docs/PIANO_CARICA_APP.md
  - docs/ISTRUZIONI_APP_CLAUDE.md
  - deploy/keycloak/themes/argo/email/html/event-update_credential.ftl
  - deploy/keycloak/themes/argo/email/html/executeActions.ftl
  - deploy/keycloak/themes/argo/email/html/template.ftl
  - deploy/keycloak/themes/argo/email/messages/messages_en.properties
  - deploy/keycloak/themes/argo/email/messages/messages_it.properties
  - deploy/keycloak/themes/argo/email/theme.properties
---

## Decided
- Static apps uploaded from the dashboard (applications/site.py): `/srv/apps/<slug>` is a RELATIVE symlink to `.releases/<slug>/<id>`, swapped with os.replace. Relative because api (/srv/apps) and proxy (/srv) mount the folder at different paths. Only 2 releases are kept, and rollback swaps them (so it can also go forward again). Metadata lives in `.releases/<slug>/<id>.json`: no DB table, no migration.
- A real folder `<slug>` (not a symlink) = published from outside Argo (segnaletica via the pev-app CI): Argo reports `source: external` and refuses to overwrite it.
- Upload = PUT with the raw body and `?filename=` (no multipart, no python-multipart), streamed with a 150 MB cap. Publish/rollback need iam-owner or iam-admin plus passkey confirmation.
- Proxy: a catch-all `https://` block with `tls { on_demand }`; slug = `{labels.2}`, which works inside `forward_auth uri` and `rewrite` (tested). Global `on_demand_tls { ask http://argo/api/portal/tls-ok }`: Argo's own Caddyfile has an `http://argo` site because it matches by Host and the ask call arrives with Host "argo".
## Watch out
- In Caddy 2.11.9, `@m header Sec-Fetch-Mode cors same-origin` fails with "malformed header matcher: expected field". It works as `header_regexp Sec-Fetch-Mode ^(cors|same-origin)$`. Named matchers inside `handle_response` don't parse: define them in the snippet, before `forward_auth`. Inside handle_response use `route {}`, otherwise `redir` runs before `respond`.
- The proxy is not restarted by deploy.sh: Caddyfile changes need `docker compose up -d --force-recreate caddy` in deploy/proxy. `/srv/apps` must be writable by uid 10001.
