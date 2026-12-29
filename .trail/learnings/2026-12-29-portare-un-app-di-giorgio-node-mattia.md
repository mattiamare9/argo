---
title: "Portare un'app di Giorgio (Node + Office) sulla VPS: fetch di Node ignora Host, Tahoma sta in fonts-wine"
author: Mattia
date: 2026-12-29
branch: main
cost: { minutes: 47, tokens: 987927 }
id: l-fc63c9fb
scope: repo
status: active
src: agent
touches:
  - docs/GUIDA_VPS.md
---

## Decided
- Riunioni (repo mattiamare9/riunioni, sito deploy/proxy/sites/riunioni.caddy sulla VPS): ramo `giorgio` = revisioni di Drive senza chiavi, `main` = adattata; la revisione successiva si unisce con git merge.
- Word ed Excel dei modelli MOS si compilano con python-docx/openpyxl e LibreOffice. Serve il pacchetto Debian fonts-wine collegato in /usr/share/fonts: senza Tahoma vero il MOS 2.3 passa da 1 a 2 pagine.
- L'indirizzo di un'app già presente si imposta con `update` di applications/service.py da uno script nel contenitore api: import-access sulle app esistenti cambia solo i ruoli.
## Tried and ruled out
- `fetch` di Node per il ponte: ignora l'intestazione Host senza dare errore, e Argo riconosce accessi.safetia.it da lì. Si usa http.request.
- Carattere Tahoma da fontconfig senza collegamento: fonts-wine installa in /usr/share/wine/fonts, che fontconfig non legge.
## Watch out
- Le copie di Giorgio contengono le chiavi cifrate in server.js: toglierle prima di ogni commit.
- docs/GUIDA_VPS.md descrive la pubblicazione: `deploy/pubblica.sh` interrompe le trascrizioni in corso.
