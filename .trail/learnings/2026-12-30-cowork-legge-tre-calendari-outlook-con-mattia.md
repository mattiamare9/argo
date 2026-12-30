---
title: "Cowork legge tre calendari Outlook con due chiavi; un'app può avere più chiavi graph e GRAPH_SOLO le chiude la posta"
author: Mattia
date: 2026-12-30
branch: main
cost: { minutes: 26, tokens: 584888 }
id: l-a0de166f
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
  - backend/app/modules/apikeys/service.py
  - backend/tests/test_apikeys.py
  - backend/tests/test_relay.py
---

## Decided
- `_check_one_key_per_app` in `backend/app/modules/apikeys/service.py` lascia passare graph: una chiave per casella, l'app la nomina con X-Argo-Chiave.
- `GRAPH_SOLO` in `backend/app/modules/apikeys/relay.py`: Cowork può solo leggere calendari, creare e cancellare eventi e fare sendMail, e solo dal suo servizio. La posta di quelle caselle resta chiusa anche se l'app Entra la potrebbe leggere.
- In Entra resta una sola app «chichiama», con Calendars.ReadWrite dal 30/12/2026: vale per tutta l'azienda, il limite per casella lo mette il ponte.
- «Prenotazione CoWork» è un calendario secondario della casella del titolare: ci si arriva da formazione@, con cui è condiviso, senza una chiave sulla sua casella.
## Tried and ruled out
- App Entra separata con limiti in Exchange (RBAC for Applications): più sicura, scartata per il tempo. Se si riprende, il permesso non va concesso anche in Entra: si sommano e il limite non vale più.
- Condividere i calendari con automazione@: Argo entra come applicazione, non come utente.
## Watch out
- Nei corsi di formazione@ l'aula sta nel campo Luogo, non nel titolo.
- Token Graph in cache fino a un'ora: dopo un permesso nuovo riavviare l'api o aspettare.
