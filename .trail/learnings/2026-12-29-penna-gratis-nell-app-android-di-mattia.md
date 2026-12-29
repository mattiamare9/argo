---
title: "Penna gratis nell'app Android di Sopralluogo dal ponte di Argo; le correzioni 2.3 al codice di Giorgio vanno rimesse a ogni sua revisione"
author: Mattia
date: 2026-12-29
branch: main
cost: { minutes: 5, tokens: 48270 }
id: l-34c6ef93
scope: repo
status: active
replaces: l-37b52f31
src: agent
touches:
  - deploy/restore-riunioni.sh
  - backend/app/modules/apikeys/router.py
---

## Decided
- Rotta `POST /api/relay/sopralluogo/grafia` in `backend/app/modules/apikeys/router.py`: token Argo e gruppo app-sopralluogo, nessuna chiave. L'app Android non ha i cookie del portinaio, quindi non può usare `/api/penna-grafia` del sito. L'API raggiunge Riunioni da `http://caddy:8081` (`deploy/caddy/Caddyfile`), solo `/interno/grafia`.
- Sopralluogo 2.3 corregge tre difetti dell'originale: la posizione arrivata in ritardo chiudeva il foglio a penna, copriva le note con il vecchio modulo e poteva finire nel sopralluogo aperto dopo (`rileva()` in app.js); una lettura della penna in ritardo poteva entrare nelle note di un altro cliente (`perQuesto` in penna.js).
- `deploy/restore-riunioni.sh` estrae dal più vecchio: di un file salvato in più versioni resta l'ultima.
## Tried and ruled out
- Collegare il contenitore api alla rete `proxy`: tutte le app potrebbero chiamare l'API saltando Caddy.
## Watch out
- Giorgio non ha queste correzioni: portando una sua revisione nuova si perdono. `prova.py` del repo sopralluoghi fallisce se mancano.
- `trail check` può segnalare un falso conflitto con la nota sull'indirizzo pubblico della VPS: il nome `caddy` è interno a Docker.
