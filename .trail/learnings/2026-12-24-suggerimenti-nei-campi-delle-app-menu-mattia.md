---
title: "Suggerimenti nei campi delle app: menu disegnato dalla pagina, non <datalist> (reminderpagamenti, clienti esclusi)"
author: Mattia
date: 2026-12-24
branch: main
cost: { minutes: 1, tokens: 1602 }
id: l-8b8ae6e5
scope: repo
status: active
src: agent
---

## Decided
- In reminderpagamenti (repo a parte, web/app.js: suggerisci, scegliSuggerito; stile #suggeriti in web/pagina.css) i nomi dei clienti esclusi si suggeriscono con un menu della pagina, perché così si prova con Playwright e ha lo stile delle altre tendine (.pop, .pop-lista di tema.css). I nomi vengono dai documenti Odoo già caricati, senza rotte nuove.
- Il testo libero resta ammesso, perché un cliente senza documenti letti non compare tra i suggerimenti.

## Tried and ruled out
- <datalist> nativo: scartato perché Chrome senza finestra non mostra i suggerimenti e la scelta da tastiera non si può provare. Nella prova Invio salvava le lettere digitate invece del nome, e qui una voce sbagliata ferma mail ai clienti.

## Watch out
- cliente_escluso in svc/logica.py confronta parte del nome, quindi «Rossi Srl» esclude anche «F.lli Rossi Srl». Per un solo cliente usare l'ID Odoo.
- svc/.venv di reminderpagamenti è senza openpyxl, quindi pytest lì fallisce: usare uv run --no-project --with-requirements requirements.txt --with httpx --with pytest python -m pytest.
