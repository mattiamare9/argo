---
title: "Portinaio: OAUTH2_PROXY_CSRF_EXPIRE era ignorata (nome giusto OAUTH2_PROXY_COOKIE_CSRF_EXPIRE); la pagina 403 del callback riporta da sola all'app"
author: Mattia
date: 2026-12-28
branch: graph-piu-caselle
cost: { minutes: 13, tokens: 372833 }
id: l-562ff7f5
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
  - backend/app/modules/apikeys/schemas.py
  - backend/app/modules/apikeys/service.py
  - backend/tests/test_relay.py
  - frontend/src/features/keys/KeysPage.tsx
  - deploy/proxy/compose.yaml
---

## Decided
- Il 403 «Unable to find a valid CSRF token» su accessi/oauth2/callback è di oauth2-proxy, non di Argo. Causa misurata il 28/12: il cookie _argo_apps_csrf aveva Max-Age=900, perché deploy/proxy/compose.yaml usava OAUTH2_PROXY_CSRF_EXPIRE. Il nome giusto si ricava dal campo cfg: OAUTH2_PROXY_COOKIE_CSRF_EXPIRE. Un nome sbagliato non dà errori.
- deploy/proxy/login/error.html (OAUTH2_PROXY_CUSTOM_TEMPLATES_DIR) sostituisce la pagina di serie: per il solo errore CSRF torna all'app letta da state, al massimo una volta al minuto (sessionStorage); altrimenti mostra «Accedi di nuovo».
- Serve anche con le 12 ore: il cookie CSRF è uno per browser, la prima scheda che completa il login lo cancella alle altre.

## Tried and ruled out
- Rimando fatto da Caddy: con i cookie bloccati andrebbe in loop, perché anche il freno sarebbe un cookie.
- «Sign in» di serie: rd vale "/", quindi si finisce sul pannello di Argo e non nell'app.
- OAUTH2_PROXY_COOKIE_CSRF_PER_REQUEST: non adottata, favicon e immagini senza login avviano altri login e accumulano cookie.

## Watch out
- state arriva dall'URL: si accettano solo https e il dominio padre, altrimenti è un rimando aperto.
- deploy.sh non tocca il proxy: sulla VPS, dopo il deploy, `docker compose up -d apps-login` in deploy/proxy.
- Le variabili OAUTH2_PROXY_* si verificano dall'effetto (Max-Age del cookie), non dal file.
