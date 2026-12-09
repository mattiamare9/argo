---
title: "App services reach the relay with the user's own token via Caddy header_up, and Enable Banking keys are one per bank chosen by X-Argo-Chiave"
author: Mattia
date: 2026-12-09
branch: main
cost: { minutes: 67, tokens: 645657 }
id: l-0c0c7e0c
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
  - backend/app/modules/apikeys/router.py
  - backend/app/modules/apikeys/service.py
  - backend/tests/test_relay.py
  - docs/ISTRUZIONI_APP_CLAUDE.md
  - deploy/proxy/portal/index.html
---

## Decided
- movimentibanca-svc (repo mattiamare9/movimentibanca) calls `/api/relay/movimentibanca/enablebanking/...` with the
  logged-in user's token: its Caddy site does `header_up Authorization "Bearer {http.request.header.X-Auth-Request-Access-Token}"`
  on /svc/. No Keycloak service client is needed for user-triggered work, and the audit log shows the real person.
  Scheduled work (presenze-svc) still needs a service client (svc-presenze), since there is no user.
- Enable Banking restricted apps are one per bank (UniCredit, Fineco, Credem), so `_check_one_key_per_app` in
  `backend/app/modules/apikeys/service.py` skips provider enablebanking; `key_for` in `relay.py` takes the key name from
  the X-Argo-Chiave header (dropped before forwarding) and answers 400 if the app has several keys and names none.
## Watch out
- Other providers keep the one-key-per-app rule on purpose: a silent pick between two keys was the reason for it.
