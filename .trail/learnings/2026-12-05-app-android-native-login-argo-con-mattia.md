---
title: "App Android native: login Argo con argo-mobile (uno schema per app); Appunti usa OpenAI + Claude dal ponte"
author: Mattia
date: 2026-12-05
branch: main
cost: { minutes: 30, tokens: 253656 }
id: l-cdceccc1
scope: repo
status: active
replaces: l-43148fac
src: agent
touches:
  - deploy/proxy/portal/index.html
  - deploy/keycloak/themes/argo/login/messages/messages_en.properties
  - deploy/keycloak/themes/argo/login/messages/messages_it.properties
  - deploy/keycloak/themes/argo/login/resources/css/argo.css
  - deploy/keycloak/themes/argo/login/theme.properties
  - frontend/src/components/layout/AppLayout.tsx
  - frontend/src/features/dashboard/DashboardPage.tsx
  - deploy/keycloak/apps-client.sh
---

## Decided
- App Android native (Java, senza Capacitor) come Blocco appunti si collegano ad Argo con il client argo-mobile: ogni app ha il suo schema di ritorno (<package>:/argo) in redirectUris, aggiunto in deploy/keycloak/apps-client.sh, che ora lo riscrive a ogni esecuzione.
- Regole di accesso copiate da CatturaPagine (ArgoLogin.cs): controllo ogni 24 h, offline max 7 giorni, blocco dopo 2 no; un login esplicito senza il gruppo blocca subito.
- Appunti non è diventata PWA: registrazione a schermo spento e dettatura continua non reggono nel browser, e riscrivere ~165 KB di Java era rischioso.
- Appunti 2.3 usa OpenAI gpt-4o-transcribe-diarize (audio per parlante) + Claude (OCR, relazione) invece di Gemini: scelta del titolare per non aggiungere un fornitore; costo ~0,4 $/ora di riunione contro ~0,1 di Gemini, nessun canone fisso per nessuna delle API. Il provider gemini resta nel ponte ma non è usato.
## Watch out
- psql -c con più istruzioni gira in una sola transazione: un errore nella seconda annulla anche l'UPDATE della prima. Una istruzione per -c, o un file .sql.
- Audio a OpenAI in un solo file: limite 25 MB, a 24 kbps Opus circa 2 h 15'. Le riunioni non superano le 2 ore (detto dal titolare), quindi niente spezzatura; se servisse, pezzi registrati durante la riunione e tagliati nelle pause.
