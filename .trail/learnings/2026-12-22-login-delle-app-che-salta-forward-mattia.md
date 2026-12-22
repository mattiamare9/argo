---
title: "Login delle app che salta: forward_auth di Caddy non riporta al browser il cookie rinnovato da oauth2-proxy; le pagine chiamano /oauth2/userinfo ogni 3 minuti"
author: Mattia
date: 2026-12-22
branch: main
cost: { minutes: 662, tokens: 4130542 }
id: l-8429575a
scope: repo
status: active
src: agent
touches:
  - deploy/proxy/portal/index.html
  - backend/app/modules/apikeys/relay.py
  - backend/app/modules/apikeys/schemas.py
  - backend/app/modules/apikeys/service.py
  - backend/tests/test_relay.py
  - frontend/src/features/keys/KeysPage.tsx
  - backend/app/cli.py
  - backend/app/modules/employees/__init__.py
  - backend/app/modules/employees/models.py
  - backend/app/modules/employees/repository.py
---

## Decided
- Causa (misurata 22/12 sul log di proxy-apps-login-1): con OAUTH2_PROXY_COOKIE_REFRESH=4m il proxy rinnova su Keycloak, ma la risposta di forward_auth (deploy/proxy/Caddyfile, snippet argo_login/argo_portal) non porta il Set-Cookie al browser. Il cookie resta quello vecchio e OGNI richiesta rinnova: ~170-270 rinnovi/ora per utente invece di 15, a raffiche nello stesso secondo. Durante un deploy di Argo login.safetia.it dà 502 per qualche secondo e quelle richieste prendono 401 («Sessione scaduta»).
- Rimedio: ogni pagina chiama `fetch("/oauth2/userinfo")` ogni 3 minuti. /oauth2/* passa da reverse_proxy diretto (non forward_auth), quindi il cookie rinnovato arriva. Misurato: 6 rinnovi in 30 min, ognuno nello stesso secondo di una userinfo. Il cookie vale per tutto .safetia.it, quindi una pagina aperta copre tutte le app del browser.
- Messo in: portale (deploy/proxy/portal/index.html), tema.js di vendite/reminderpagamenti/adempimenti/movimentibanca/presenze, ChiChiama app.js, sopralluoghi app/index.html, piantine pev-app/index.html, competitorfinder index.html. Non nelle pagine di download (appunti, catturapagine, assistente).
- ChiChiama in più: dopo un 401 ricontrolla ogni 5 s per 30 s poi ogni 10 s, e mostra «Sessione scaduta» solo dopo 30 s.

## Tried and ruled out
- Redis come session store di oauth2-proxy: risolve alla radice ma aggiunge un servizio (se cade, tutti fuori) e fa rifare il login a tutti; il carico su Keycloak è trascurabile (0,46% CPU). Rimandato.
- Copiare il Set-Cookie nella risposta di forward_auth in Caddy: il cookie è diviso in più pezzi (_argo_apps_0/_1), fragile.
- Togliere COOKIE_REFRESH: il ponte /argo-api usa l'access token (5 min), serve il rinnovo.

## Watch out
- Ogni app nuova dietro argo_login deve avere la chiamata a /oauth2/userinfo ogni 3 minuti (insieme a controlli.js e alla corsia della barra di scorrimento).
- La scadenza vera del login resta 7 giorni (realm: ssoSessionMaxLifespan 604800).
