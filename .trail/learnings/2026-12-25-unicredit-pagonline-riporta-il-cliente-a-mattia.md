---
title: "UniCredit PagOnline riporta il cliente a notifyURL anche se annulla: l'esito lo dice solo verify"
author: Mattia
date: 2026-12-25
branch: unicredit-ponte
cost: { minutes: 30, tokens: 433118 }
id: l-840f6f33
scope: repo
status: active
src: agent
---

## Decided
- Il ponte (backend/app/modules/apikeys/unicredit.py) espone solo init e verify, firmati in Argo. Storni e rimborsi restano nel backoffice UniCredit.
- L'app cowork conferma solo con verify = IGFS_000. shopID = codice della prenotazione, un tentativo per prenotazione.
## Tried and ruled out
- Distinguere il pagamento fallito con un parametro in errorURL: annullando, UniCredit torna comunque a notifyURL. Si legge rc (IGFS_20090 annullato, IGFS_908 negata, IGFS_814 in corso).
- Chiave di prova in Argo: il certificato di testeps ha un altro nome e l'eccezione non deve esistere in produzione. Le prove usano il modulo da uno script locale.
## Watch out
- La risposta di verify non contiene l'importo: vale quello firmato in init.
- Ambiente di prova, terminale UNI_ECOM: la carta 5555555555554444 viene approvata, la 4111111111111111 negata.
- In Playwright context.route non intercetta i rimandi: il ritorno dalla banca finiva sul dominio vero. Per provare in locale si manda un notifyURL http://localhost.
