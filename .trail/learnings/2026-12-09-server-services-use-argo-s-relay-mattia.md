---
title: "Server services use Argo's relay with a Keycloak service account in group app-<slug>; the token must be requested with scope=openid"
author: Mattia
date: 2026-12-09
branch: main
cost: { minutes: 1, tokens: 1436 }
id: l-27bb9aa2
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
---

## Decided
- `deploy/keycloak/service-client.sh` creates a confidential client per VPS service (first: `svc-presenze`,
  group `app-statolavoratori`) because the relay (`backend/app/modules/apikeys/relay.py`, `authorize`) only
  accepts a Keycloak token whose groups include app-<slug>: this way keys stay in Argo and the service is
  treated like any user of the app. The secret goes into the service's own .env
  (`/root/presenze/deploy/.env`, PRESENZE_KC_SECRET), never printed. The worker leaves that user alone (not an employee).
- From the `proxy` Docker network: token at https://login.safetia.it/... (network alias on Caddy),
  relay at http://argo/api/relay/<app>/<provider>/... with `Host: accessi.safetia.it`, because the public IP is not reachable from containers.
## Watch out
- client_credentials without `scope=openid` fails: userinfo (`bearer_claims`) rejects the token and the relay answers 401
  "Token non valido o scaduto".
- Do not run these kcadm scripts with `ssh host bash -s < script`, otherwise `docker compose exec -T` reads stdin and
  swallows the rest of the script (it stops silently after the login). Copy the file and run it with </dev/null.
- Graph keys allow everything under /users/<mailbox>/ (reading mail too), so adding an app to "Usata da"
  lets every user of that app read the mailbox from the browser.
