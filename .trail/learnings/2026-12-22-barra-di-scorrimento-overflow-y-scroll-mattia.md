---
title: "Barra di scorrimento: overflow-y scroll + corsia colorata da script; scrollbar-gutter lascia una striscia vuota accanto alla testata"
author: Mattia
date: 2026-12-22
branch: main
cost: { minutes: 10, tokens: 103536 }
id: l-11dd274d
scope: repo
status: active
replaces: l-00b65b0c
src: agent
---

## Decided
- Pagine con testata a tutta larghezza (portale, ChiChiama, Vendite, Reminder, Adempimenti, Movimenti banca, Stato lavoratori, Sopralluogo, Segnaletica, Marketing): `html { overflow-y: scroll }` + `::-webkit-scrollbar` 8px + script «corsia» (tema.js, oppure in fondo a index.html), che riscrive la regola `body::-webkit-scrollbar-track` con i colori di testata, avvisi sopra e velo dei dialog.
- Dashboard Argo, login e pagine di download senza testata: resta `scrollbar-gutter: stable`.
- Stesso stile ovunque: 8 px, cursore grigio semitrasparente.

## Tried and ruled out
- `scrollbar-gutter: stable` con una testata colorata: lo spazio riservato mostra lo sfondo della pagina e Chrome non permette di dipingerlo (provati gradiente su html e background-attachment fixed). Segnalato dall'utente su ChiChiama.
- `html::-webkit-scrollbar-track`: ignorato, per la barra della pagina vale lo stile di `body`.
- Colori con una variabile CSS aggiornata da JS: Chrome non ridisegna la barra; va riscritta la regola.
- Iniettare il CSS dal proxy: Caddy non modifica l'HTML senza un modulo in più.

## Watch out
- In Chrome `scrollbar-width`/`scrollbar-color` annullano `::-webkit-scrollbar`: solo dentro `@supports not selector(::-webkit-scrollbar)`.
- Misurare le larghezze non basta: confrontare i pixel accanto al bordo destro (x=1270 e 1279) in uno screenshot, con `ignoreDefaultArgs: --hide-scrollbars`, anche con avvisi e finestre aperte.
- Con `html { overflow-y: scroll }`, `body { overflow: hidden }` non blocca più lo scorrimento della pagina.
