---
title: "Cowork si paga con UniCredit PagOnline: indirizzo, ambiente di prova e firma sono nel manuale pubblico, non vanno chiesti"
author: Mattia
date: 2026-12-24
branch: main
cost: { minutes: 4, tokens: 53251 }
id: l-036be86d
scope: repo
status: active
replaces: l-20c145f6
src: agent
touches:
  - frontend/src/features/keys/KeysPage.tsx
  - backend/app/modules/apikeys/schemas.py
  - backend/app/modules/apikeys/relay.py
---

## Decided
- Mattia ha scelto UniCredit (23/12/2026). Una prenotazione non pagata non vale (24/12/2026). Dettagli tecnici in docs/PIANO_COWORK_CHAT.md.
- La chiave «UniCredit · POS virtuale (PagOnline)» resta «Solo da conservare» in frontend/src/features/keys/KeysPage.tsx perché `provider` è vuoto: servono il provider in backend/app/modules/apikeys/schemas.py e la firma in backend/app/modules/apikeys/relay.py, insieme al pagamento.

## Tried and ruled out
- Stripe e PayPal: scartati da Mattia.
- Aggiungere subito solo il provider: scartato perché il ponte non saprebbe firmare le richieste.
- Chiedere a UniCredit indirizzo, terminale di prova e regole della firma: inutile, perché il wsdl reale risponde e il manuale v12 pubblica terminale e chiave di prova. Init e verify provati con esito corretto.

## Watch out
- Il manuale api_manual.pdf risponde 403 a curl senza User-Agent da browser, quindi sembrava non scaricabile.
- L'ambiente di prova ha un certificato con un altro nome (netsgroup.com): l'eccezione vale solo lì, mai in produzione, altrimenti si accetterebbe un server falso.
- I tre terminali in Argo hanno la stessa chiave: non è un errore di copia, perché UniCredit la accetta su tutti e tre e ne rifiuta una sbagliata.
