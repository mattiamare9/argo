---
title: "Barra di scorrimento: scrollbar-gutter stable + ::-webkit-scrollbar 8px in ogni pagina; scrollbar-width/color in Chrome annullano lo stile"
author: Mattia
date: 2026-12-22
branch: main
cost: { minutes: 10, tokens: 85389 }
id: l-00b65b0c
scope: repo
status: active
src: agent
touches:
  - deploy/keycloak/themes/argo/login/resources/css/argo.css
  - deploy/keycloak/themes/argo/login/theme.properties
  - deploy/proxy/portal/index.html
  - frontend/DESIGN.md
  - frontend/src/index.css
  - backend/app/modules/apikeys/relay.py
  - backend/tests/test_relay.py
---

## Decided
- Stesso blocco CSS in tutte le pagine (frontend/src/index.css, deploy/keycloak/themes/argo/login/resources/css/argo.css, deploy/proxy/portal/index.html e i repo delle app): posto della barra sempre riservato, barra 8px semitrasparente uguale in chiaro e scuro. Per le app con tema.css il blocco sta lì, ed è identico in tutte.
- Le pagine di download di Diario, Blocco appunti e CatturaPagine: commit con [skip ci] e modifica diretta in /srv/apps/<app>/index.html, perché ogni push crea una nuova versione del programma.
## Tried and ruled out
- Iniettare il CSS dal proxy: Caddy non modifica l'HTML senza un modulo in più.
- `overflow-y: scroll`: mostra una barra vuota anche nelle pagine corte.
## Watch out
- In Chrome `scrollbar-width` o `scrollbar-color` (ereditato) disattivano `::-webkit-scrollbar`: stanno solo dentro `@supports not selector(::-webkit-scrollbar)`.
- Prova: Playwright con ignoreDefaultArgs ["--hide-scrollbars"]; misurare la larghezza di body, non documentElement.clientWidth, che conta anche il posto riservato.
- Quota artifact di GitHub esaurita il 2026-12-22: le build che usano upload-artifact su main falliscono.
