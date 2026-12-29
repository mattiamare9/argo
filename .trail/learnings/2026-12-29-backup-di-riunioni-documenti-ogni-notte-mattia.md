---
title: "Backup di Riunioni: documenti ogni notte, voci e foto una volta sola, perché i backup di Argo non hanno rotazione"
author: Mattia
date: 2026-12-29
branch: main
cost: { minutes: 7, tokens: 37219 }
id: l-ec918460
scope: repo
status: active
src: agent
touches:
  - Makefile
  - deploy/backup.sh
  - deploy/restore-riunioni.sh
  - docs/GUIDA_VPS.md
---

## Decided
- Mattia ha chiesto anche gli audio, compressi (29/12/2026). `deploy/backup.sh` mette documenti e database nel backup di ogni notte; audio e foto vanno una volta sola in `/var/backups/argo/riunioni-media`, cifrati uno per uno.
- Dei video si salva la sola voce: molte riunioni sono registrate in video e l'immagine pesa troppo.
- I nomi in `riunioni-media` sono impronte, perché il percorso vero contiene il nome del cliente; il percorso sta dentro il file cifrato.
- ffmpeg gira dall'immagine `riunioni-riunioni`: sulla VPS non è installato, e così funziona anche con l'app ferma.
## Tried and ruled out
- Audio dentro il backup notturno: i vecchi backup non si cancellano mai, quindi ogni registrazione verrebbe ricopiata ogni notte.
## Watch out
- Il database di Riunioni sta in una sottocartella del volume: il modello `*/_data/*.db` non lo prendeva. Una nuova app con il database più in basso va aggiunta a mano.
- Chi cancella una riunione la lascia comunque in `riunioni-media`: il tempo di conservazione è da decidere.
- Tutto resta sulla stessa VPS: manca ancora la copia esterna.
