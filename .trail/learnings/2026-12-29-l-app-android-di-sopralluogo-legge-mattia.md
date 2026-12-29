---
title: "L'app Android di Sopralluogo legge la penna gratis dal ponte di Argo, passando dal Caddy interno e non dalla rete proxy"
author: Mattia
date: 2026-12-29
branch: main
cost: { minutes: 7, tokens: 47469 }
id: l-37b52f31
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
  - backend/app/modules/apikeys/router.py
  - backend/tests/test_relay.py
  - deploy/caddy/Caddyfile
---

## Decided
- Rotta `POST /api/relay/sopralluogo/grafia` in `backend/app/modules/apikeys/router.py`: token Argo e gruppo app-sopralluogo, nessuna chiave. L'app Android non ha i cookie del portinaio, quindi non può usare `/api/penna-grafia` del sito.
- L'API raggiunge Riunioni da `http://caddy:8081` (`deploy/caddy/Caddyfile`), che lascia passare solo `/interno/grafia`.
## Tried and ruled out
- Collegare il contenitore api alla rete `proxy`: tutte le app potrebbero chiamare l'API saltando Caddy.
## Watch out
- `trail check` segnala un falso conflitto con la nota sull'indirizzo pubblico della VPS: qui il nome `caddy` è interno a Docker.
- In Sopralluogo `rileva()` (app.js) fa `show('sopr')` quando arriva la posizione, anche se si è già sul foglio a penna: nelle prove bisogna aspettare la posizione. Difetto di Giorgio, non corretto.
