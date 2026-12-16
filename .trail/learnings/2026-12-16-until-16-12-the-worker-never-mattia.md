---
title: "Until 16/12 the worker never ran reconcile_app_groups: new sso apps got no Keycloak group"
author: Mattia
date: 2026-12-16
branch: main
cost: { minutes: 26, tokens: 383678 }
id: l-152436cf
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/models.py
  - backend/app/modules/apikeys/relay.py
  - backend/app/modules/apikeys/schemas.py
  - backend/app/modules/apikeys/service.py
  - backend/tests/test_relay.py
  - frontend/src/features/keys/KeysPage.tsx
  - backend/app/worker/__main__.py
  - deploy/keycloak/service-client.sh
---

## Decided
- `backend/app/worker/__main__.py` now calls `provisioning.reconcile_app_groups(db)` right after each heartbeat
  (every HEARTBEAT_INTERVAL). Commit 0bac0fa (30/11) added the function and its tests but never wired it into the
  worker: role, matrix and new-app changes only reached Keycloak on invite or name review. Found when app `vendite`
  (16/12) got no `app-vendite` group, so `deploy/keycloak/service-client.sh` stopped at "gruppo non trovato".
## Watch out
- Before wiring it, a dry run on prod (desired_groups vs app_group_requests, counts only) showed one change only:
  +app-vendite for one admin. If a future change to roles/matrix looks wrong, the worker now applies it within
  ~30 s: dry-run the same comparison first.
- A new sso app's group appears only once someone with live access is entitled to it (admin always is).
