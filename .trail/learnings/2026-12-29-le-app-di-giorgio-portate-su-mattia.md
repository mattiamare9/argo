---
title: "Le app di Giorgio portate su Argo prendono subito testata, tendine, dissolvenza e invito PWA di Argo; Riunioni li tiene in file a parte"
author: Mattia
date: 2026-12-29
branch: main
cost: { minutes: 1, tokens: 2323 }
id: l-76488a14
scope: repo
status: active
src: agent
touches:
  - deploy/proxy/portal/index.html
---

## Decided
- Riunioni (repo riunioni, solo versione web): `app/pubblico/argo.css`, `argo.js` e `controlli.js` (copiato da cowork) danno testata, menu, tendine, dissolvenza e barra di scorrimento, come `deploy/proxy/portal/index.html`. Stanno in file a parte because altrimenti una revisione di Giorgio li coprirebbe; il README dice cosa conservare.
- «Le tue app» al posto di «Indietro», because Mattia vuole la stessa barra in tutte le app. «Le tue app» ed Esci salvano prima di uscire; con una registrazione in corso niente dissolvenza, because il browser chiede conferma e, annullando, la pagina resterebbe sbiadita.
- Solo tema chiaro, senza tasto tema, because le schermate di Riunioni hanno colori fissi e in scuro non si leggerebbero.
## Tried and ruled out
- Togliere dal manifesto l'icona SVG che sta dietro il login: inutile, because Chrome propone comunque l'installazione con i PNG `/icon-*.png`, che `deploy/proxy/Caddyfile` lascia passare senza login insieme a `/manifest.webmanifest`.
## Watch out
- In finestra anonima Chrome non manda mai `beforeinstallprompt` (errore `in-incognito`): con Playwright serve `launch_persistent_context`.
- Prima di ripubblicare Riunioni usare `docker top riunioni-riunioni-1` senza `-eo args`, because senza il pid fallisce con "Couldn't find PID field" e l'esito vuoto sembra «nessuno».
- Il server di Riunioni risponde 421 se l'Host non è riunioni.safetia.it.
