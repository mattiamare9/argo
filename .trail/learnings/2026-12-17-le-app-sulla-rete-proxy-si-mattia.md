---
title: "Le app sulla rete proxy si parlano col token Keycloak verificato via userinfo, non con X-Argo-User; l'errore di Reminder resta finché non si aggiorna"
author: Mattia
date: 2026-12-17
branch: main
cost: { minutes: 1, tokens: 1591 }
id: l-1edf6773
scope: repo
status: active
src: agent
---

## Decided
- Service-to-service calls between apps (e.g. reminderpagamenti-svc → movimentibanca-svc `GET /movimenti`) carry the caller's Keycloak service-account token; the called service asks Keycloak userinfo who it is and checks the name against an allow-list (`LETTORI` in movimentibanca svc/app.py).
- Why: every app container sits on the shared `proxy` docker network, so `X-Argo-User` — set by Caddy only for browser traffic — can be forged by any other app on direct internal calls.

## Watch out
- Deploy order for this kind of change: first the caller that starts sending the token, then the service that starts requiring it.
- Endpoints that still read only X-Argo-User are open to any container on `proxy`.
- reminderpagamenti keeps the last refresh error in memory (`_stato["errore"]`); with RP_PRONTO=0 there is no hourly refresh, so a fixed cause (like a key without provider → relay 403) keeps showing until «Aggiorna dati» or POST /aggiorna.
