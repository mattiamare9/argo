---
title: Cowork si paga con UniCredit PagOnline (non Stripe/PayPal); una chiave senza provider resta «Solo da conservare» finché il ponte non ha quel servizio
author: Mattia
date: 2026-12-22
branch: main
cost: { minutes: 26, tokens: 177493 }
id: l-20c145f6
scope: repo
status: active
src: agent
touches:
  - frontend/src/features/keys/KeysPage.tsx
  - backend/app/modules/apikeys/schemas.py
  - backend/app/modules/apikeys/relay.py
---

## Decided
- Mattia ha scelto UniCredit per il pagamento di Cowork (23/12/2026). Piano in docs/PIANO_COWORK_CHAT.md.
- La chiave «UniCredit · POS virtuale (PagOnline)» è assegnata a cowork, linkpagamenti e reminderpagamenti e contiene tre terminali (selettore, Bancomat Pay, carte).
- «Solo da conservare» in frontend/src/features/keys/KeysPage.tsx dipende solo da `provider` vuoto, non da `used_by`. Per spostarla serve un provider nuovo in backend/app/modules/apikeys/schemas.py, la firma delle richieste in backend/app/modules/apikeys/relay.py, l'etichetta in KeysPage.tsx e i test: si fa insieme al pagamento.

## Tried and ruled out
- Stripe e PayPal: proposto Stripe, scartato da Mattia.
- Aggiungere subito solo il provider: cambierebbe l'etichetta, ma il ponte non saprebbe usare la chiave.

## Watch out
- Prima di dire che a una chiave mancano dei dati, guardarne la forma con i segreti oscurati: Giorgio incolla nel valore anche indirizzi, terminali e note.
- I tre terminali hanno la stessa chiave di firma: da controllare nel backoffice UniCredit.
- Mancano indirizzo del servizio, terminale di prova e regole certe della firma.
