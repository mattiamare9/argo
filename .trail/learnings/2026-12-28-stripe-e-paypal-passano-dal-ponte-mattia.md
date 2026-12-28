---
title: "Stripe e PayPal passano dal ponte solo per i servizi; il pagamento nasce da un POST e l'incasso vale solo se lo conferma il servizio"
author: Mattia
date: 2026-12-28
branch: graph-piu-caselle
cost: { minutes: 15, tokens: 292722 }
id: l-ee4cd2a5
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
  - backend/app/modules/apikeys/schemas.py
  - backend/app/modules/apikeys/service.py
  - backend/tests/test_relay.py
  - frontend/src/features/keys/KeysPage.tsx
---

## Decided
- `PAGAMENTI` in `backend/app/modules/apikeys/relay.py`: creare un pagamento, seguirlo, leggere gli incassi. Mai rimborsi o prelievi. Solo account di servizio.
- Vale per Reminder pagamenti (`svc/paga.py` in quel repo). L'esclusione del 24/12 riguardava Cowork.
- Pagina pubblica `/paga/*`: nel sito Caddy un `handle /paga/*` prima di un `handle` che contiene `import argo_login`, senza toccare lo snippet comune.
## Tried and ruled out
- Creare il pagamento aprendo il link (GET): gli antivirus delle caselle aprono i link delle mail e creerebbero pagamenti a vuoto.
## Watch out
- La CSP `form-action` deve ammettere checkout.stripe.com e www.paypal.com: Chrome la applica anche al rimando dopo il POST.
- PayPal: con le stesse credenziali i pagamenti funzionano ma `v1/reporting/transactions` dà 403 finché l'app non ha «Transaction Search».
- I test del backend condividono un solo database: lanciarli in parallelo dà errori falsi.
