---
title: "Sessioni delle app: Keycloak 7 giorni, Argo admin 30 min/10 h, CSRF del portinaio 12 h"
author: Mattia
date: 2026-12-10
branch: main
cost: { minutes: 196, tokens: 1134195 }
id: l-2c15483d
scope: repo
status: active
src: agent
touches:
  - deploy/proxy/portal/index.html
  - frontend/src/features/applications/ApplicationsPage.tsx
  - backend/app/modules/applications/router.py
  - backend/app/modules/applications/schemas.py
  - backend/tests/test_portal.py
  - deploy/keycloak/themes/argo/email/html/template.ftl
  - backend/app/modules/applications/service.py
  - frontend/src/features/keys/KeysPage.tsx
  - frontend/index.html
  - frontend/public/theme.js
---

## Decided
- Realm argo: ssoSessionIdleTimeout e ssoSessionMaxLifespan 604800 (7 giorni), accessCodeLifespanLogin 43200: le app dietro il portinaio (ChiChiama, ecc.) chiedono il login al massimo una volta a settimana.
- Client argo-dashboard: client.session.idle.timeout 1800 e client.session.max.lifespan 36000, così il pannello di amministrazione di Argo resta a sessione corta.
- deploy/proxy/compose.yaml: OAUTH2_PROXY_CSRF_EXPIRE 12h.

## Watch out
- OAUTH2_PROXY_COOKIE_EXPIRE 168h da solo non basta: il portinaio rinnova il token ogni 4 min con il refresh token di Keycloak, che con idle 30 min scadeva (log: invalid_grant "Token is not active").
- Con il CSRF di default (15 min) una pagina di login rimasta aperta (PWA aperta all'avvio del PC) fallisce al ritorno: compare «Sign in» e si finisce su accessi (Argo) invece che nell'app.
- argo-realm.json viene importato solo alla prima creazione del realm (--import-realm): in produzione questi valori vanno messi anche con kcadm.
