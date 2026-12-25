---
title: "EduPLANWeb e Odoo: il ponte passa solo ai servizi, non alle persone; assegnazioni ridotte e ripristino provato"
author: Mattia
date: 2026-12-25
branch: main
cost: { minutes: 7, tokens: 27354 }
id: l-8f90a3ec
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
  - backend/tests/test_relay.py
  - deploy/assegnazioni.py
  - docs/adr/024-eduplan-e-odoo-solo-dai-servizi.md
---

## Decided
- `SOLO_SERVIZI` in `backend/app/modules/apikeys/relay.py`: `eplan`, `odoo`, `odooweb` accettano solo token con `preferred_username` che inizia per `service-account-`, because quelle chiavi vedono i dati di tutta l'azienda e il ponte non sa chi deve vedere cosa: lo decide il servizio dell'app. Vale anche per gli amministratori.
- "Usata da" ridotta alle app che le chiamano davvero: `eplan` = reminderpagamenti, vendite; `odoo` e `odooweb` = reminderpagamenti. Lo stato di prima, app per app, è nella tabella di `docs/adr/024-eduplan-e-odoo-solo-dai-servizi.md`.
- Per tornare indietro si segue l'ADR-024: passo A (assegnazioni) con `deploy/assegnazioni.py` e il JSON in `/root/backup-chiavi/` sulla VPS, passo B (blocco) con `git revert` o `deploy/deploy.sh` sull'immagine precedente. I due passi sono indipendenti. A è stato provato in produzione, B no.
## Tried and ruled out
- `gh search code` per trovare chi usa le chiavi: dà zero risultati anche per vendite, che le usa, because i repository privati non risultano indicizzati. Vanno clonati e cercati con `git grep` su ogni ramo.
- Fidarsi solo del registro del ponte: si azzera a ogni pubblicazione, perché il contenitore viene ricreato, e copriva poche ore.
## Watch out
- ChiChiama usa EduPLANWeb ma non dal ponte: `chichiama/svc/eduplan.py` entra nel sito con un utente suo, because l'API non cerca per telefono. Non serve assegnarle la chiave `eplan`.
- Un'app nuova che vuole questi dati: `deploy/keycloak/service-client.sh`, poi "Usata da". Un 403 «si usa solo dal servizio dell'app» è il blocco (cercare `ponte negato` nel log); «Nessuna chiave … è assegnata» è l'assegnazione.
- Per provare il rifiuto di una persona senza il suo login: chiamare `relay.authorize` nel contenitore api con un `httpx.MockTransport` al posto di Keycloak.
