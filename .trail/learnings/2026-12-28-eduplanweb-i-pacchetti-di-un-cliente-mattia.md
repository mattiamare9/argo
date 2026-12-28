---
title: "EduPLANWeb: i pacchetti di un cliente non si elencano (404) e searchText è ignorato; si parte dal numero e si controlla la P.IVA"
author: Mattia
date: 2026-12-28
branch: main
cost: { minutes: 11, tokens: 79638 }
id: l-49042487
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
  - backend/app/modules/apikeys/router.py
  - backend/tests/test_relay.py
  - docs/adr/024-eduplan-e-odoo-solo-dai-servizi.md
---

## Decided
- Reminder (repo reminderpagamenti, `svc/dati.py`: `indice_pacchetti`, `doc_da_pacchetto`): elenco generale `pacchetti?limit=100&offset=N` (circa 1300 righe, 5 secondi) per passare dal numero all'id, poi `pacchetti/{id}` per confrontare la P.IVA dell'azienda e `pacchetti/{id}/doc-fiscali` per il documento.
- Il legame tra Odoo ed EduPLAN è il numero di pacchetto nelle righe dell'avviso o della fattura (indicazione di Giorgio), non il numero d'ordine: lo stesso numero può essere di un altro cliente.
- Nella PAC03 l'importo per EduPLAN è l'imponibile (`_importo_ep` in `svc/pm.py`), quello per Odoo è con cassa e IVA.

## Tried and ruled out
- `aziende/{guid}/pacchetti`: 404 per tutti i clienti provati il 28/12/2026, anche con pacchetti certi. I test non lo vedevano perché usano risposte finte.
- `searchText` su `pacchetti` e `doc-fiscali`: ignorato, torna l'elenco dall'inizio. Su `aziende` funziona, con P.IVA e con nome.
- Usare il numero come id: coincidono in 1253 pacchetti su 1320, non sempre (le revisioni r1 hanno id diverso).

## Watch out
- Lo stesso numero di pacchetto può stare su due id: controllare sempre il cliente.
- L'importo da solo non identifica un cliente: più clienti pagano la stessa cifra nello stesso mese.
- `pacchetti_cliente_ep` usa ancora l'indirizzo che dà 404: le proposte dai pacchetti del cliente restano vuote.
