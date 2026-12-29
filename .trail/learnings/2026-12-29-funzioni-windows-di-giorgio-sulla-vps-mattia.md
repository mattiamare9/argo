---
title: "Funzioni Windows di Giorgio sulla VPS: posta col token della persona, penna e scansioni con RapidOCR nel contenitore di Riunioni"
author: Mattia
date: 2026-12-29
branch: main
cost: { minutes: 30, tokens: 350245 }
id: l-579fb823
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
  - backend/tests/test_relay.py
  - docs/GUIDA_VPS.md
---

## Decided
- Riunioni usa la chiave graph «Outlook automazione», non «Outlook scadenze»: quest'ultima non si può modificare perché reminderpagamenti ha già due chiavi graph e `_check_one_key_per_app` rifiuta ogni update.
- `GRAPH_SOLO_PROPRIA` in `backend/app/modules/apikeys/relay.py`: Riunioni può solo fare sendMail dalla casella di chi è collegato. Senza, chi ha l'app userebbe automazione@ dal browser via /argo-api/graph.
- Il servizio spedisce col token della persona (Caddy: X-Auth-Request-Access-Token → X-Argo-Token), mai con svc-riunioni.
- Penna e scansioni: RapidOCR, modello latino PP-OCRv5 mobile. Su 50 righe vere (IAM, RIMES) sbaglia il 16-17% dei caratteri: la bozza del verbale continua a leggerla Claude.
## Tried and ruled out
- PP-OCRv5 server (ch): 41% di errore sull'inglese e cinque volte più lento.
- Trovare le righe a penna con il rilevatore di testo: ne salta; si raggruppano i tratti da sinistra a destra, così reggono le righe in salita.
## Watch out
- RapidOCR scarica i modelli alla prima lettura, non alla creazione: in un contenitore di sola lettura vanno scaricati nel Dockerfile con una lettura vera.
- Le opzioni use_det/use_rec/use_cls restano da una chiamata alla successiva: passarle sempre tutte.
- Microsoft Graph: sendMail accetta 4 MB per richiesta, circa 2,9 MB di allegati.
