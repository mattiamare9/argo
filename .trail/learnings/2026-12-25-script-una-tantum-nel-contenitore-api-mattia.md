---
title: "Script una tantum nel contenitore api: serve import app.main, altrimenti SQLAlchemy non trova le tabelle collegate"
author: Mattia
date: 2026-12-25
branch: main
cost: { minutes: 1, tokens: 1706 }
id: l-23b6400f
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/service.py
  - backend/app/modules/applications/service.py
---

## Decided
- Chiavi e app si registrano da script con service.create (backend/app/modules/apikeys/service.py) e service.update (backend/app/modules/applications/service.py), non con SQL, because così restano validazione, cifratura e registro.
- I documenti interni di un'app (piano, disegno) stanno nel repository privato dell'app, because questo repository è pubblico.
- Un'app con una parte pubblica si pubblica prima con tutto il sito dietro argo_login, because mail e pagamento vero vanno provati prima dei clienti.
## Tried and ruled out
- Importare solo i modelli usati: applications fails with NoReferencedTableError sulla tabella roles, because i modelli collegati non sono caricati. Con import app.main ci sono tutti.
## Watch out
- Se lo script fa più operazioni, la prima può essere già salvata quando la seconda fallisce: controllare che cosa esiste prima di rilanciarlo.
- Per provare la firma UniCredit in produzione senza aprire pagamenti: verify di un pagamento inesistente dà IGFS_20023; una chiave sbagliata dà IGFS_20022.
