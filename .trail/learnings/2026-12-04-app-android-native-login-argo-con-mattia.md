---
title: "App Android native: login Argo con argo-mobile (uno schema per app) e Gemini dal ponte"
author: Mattia
date: 2026-12-04
branch: main
cost: { minutes: 119, tokens: 1077055 }
id: l-43148fac
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
  - backend/app/modules/apikeys/schemas.py
  - backend/tests/test_relay.py
  - deploy/keycloak/apps-client.sh
  - frontend/src/features/keys/KeysPage.tsx
  - docs/GUIDA_VPS.md
  - deploy/keycloak/themes/argo/login/resources/css/argo.css
  - deploy/keycloak/themes/argo/login/theme.properties
---

## Decided
- App Android native (Java, senza Capacitor) come Blocco appunti si collegano ad Argo con il client argo-mobile: ogni app ha il suo schema di ritorno (<package>:/argo) in redirectUris, aggiunto in deploy/keycloak/apps-client.sh, che ora lo riscrive a ogni esecuzione.
- Regole di accesso copiate da CatturaPagine (ArgoLogin.cs): controllo ogni 24 h, offline max 7 giorni, blocco dopo 2 no; un login esplicito senza il gruppo blocca subito.
- Appunti non è diventata PWA: registrazione a schermo spento e dettatura continua non reggono nel browser, e riscrivere ~165 KB di Java era rischioso.
## Watch out
- psql -c con più istruzioni gira in una sola transazione: un errore nella seconda annulla anche l'UPDATE della prima. Una istruzione per -c, o un file .sql.
- Gemini Files API: l'avvio dell'upload passa dal ponte, i byte dell'audio vanno diretti all'URL x-goog-upload-url di Google (upload_id, senza chiave). Non verificato con una chiave vera.
