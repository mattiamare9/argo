---
title: "Riunioni ha testata, tendine, tema chiaro/scuro e invito PWA di Argo in file a parte; la bozza resta bianca anche in scuro"
author: Mattia
date: 2026-12-29
branch: main
cost: { minutes: 6, tokens: 97201 }
id: l-be582393
scope: repo
status: active
replaces: l-76488a14
src: agent
touches:
  - deploy/proxy/portal/index.html
---

## Decided
- Riunioni (repo riunioni, solo versione web): `app/pubblico/argo.css`, `argo.js`, `tema.js` e `controlli.js` danno l'aspetto di `deploy/proxy/portal/index.html`. Stanno in file a parte because altrimenti una revisione di Giorgio li coprirebbe; il README dice cosa conservare.
- Tema scuro con il cookie `argo_tema` comune. Le caselle della bozza (`.ricco`), i moduli, le firme e il foglio a penna restano bianchi, because `daColori()` in app.js rilegge rosso e verde anche dai colori che Chrome copia nel testo mentre si modifica, e da lì vanno nel Word.
- La scelta del tema sta in `tema.js` e non in linea come nelle altre app, because la CSP di Riunioni vieta gli script nella pagina.
- «Le tue app» ed Esci salvano prima di uscire; con una registrazione in corso niente dissolvenza, because il browser chiede conferma e, annullando, la pagina resterebbe sbiadita.
## Tried and ruled out
- Togliere dal manifesto l'icona SVG che sta dietro il login: inutile, because Chrome propone comunque l'installazione con i PNG `/icon-*.png`, che `deploy/proxy/Caddyfile` lascia passare senza login.
## Watch out
- In finestra anonima Chrome non manda mai `beforeinstallprompt` (errore `in-incognito`): con Playwright serve `launch_persistent_context`.
- Prima di ripubblicare Riunioni usare `docker top riunioni-riunioni-1` senza `-eo args`, because senza il pid fallisce con "Couldn't find PID field" e l'esito vuoto sembra «nessuno».
- Il server di Riunioni risponde 421 se l'Host non è riunioni.safetia.it.
