---
title: "EduPLANWeb: la specifica dell'API si apre solo col token (api/swagger/v1/swagger.json); una scrittura ammessa dal ponte, POST leads da chichiama"
author: Mattia
date: 2026-12-28
branch: lead-chichiama
cost: { minutes: 45, tokens: 358065 }
id: l-0d2591f2
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
---

## Decided
- La specifica OpenAPI completa di EduPLANWeb è `swagger/v1/swagger.json` sotto `/api`, con il token: senza token risponde 404 e sembra non esistere.
- `EPLAN_POST` in `backend/app/modules/apikeys/relay.py`: unica scrittura ammessa `POST leads`, solo dall'app chichiama, because un contatto nuovo di solito non ha il codice fiscale, obbligatorio per `POST persone` e non per i lead (bastano Tipo e DataInserimento).
- Le scritture verso `eplan` non si ripetono dopo un errore di rete, because un lead inviato due volte sarebbe doppio; le letture sì.
## Tried and ruled out
- Inviare il modulo «Nuova persona» del sito: serve il codice fiscale e dipende dalla pagina. Scartato quando è emersa l'API.
- Cercare la documentazione sul web: non è pubblica.
## Watch out
- `GET leads?searchText=` senza risultati risponde 404, non una lista vuota.
- `searchText` non cerca per telefono: solo nome, cognome, ragione sociale, e-mail.
- I test di `backend/tests` usano un solo database: più pytest insieme si rompono a vicenda.
