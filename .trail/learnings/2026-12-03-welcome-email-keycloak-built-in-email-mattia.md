---
title: "Welcome email = Keycloak built-in 'email' event listener on UPDATE_CREDENTIAL, no Argo code"
author: Mattia
date: 2026-12-03
branch: main
cost: { minutes: 7, tokens: 65053 }
id: l-651e5fd9
scope: repo
status: active
src: agent
touches:
  - deploy/keycloak/themes/argo/email/html/template.ftl
  - deploy/keycloak/themes/argo/email/theme.properties
  - deploy/keycloak/themes/argo/login/resources/css/argo.css
  - deploy/keycloak/themes/argo/login/resources/img/argo.svg
  - deploy/keycloak/themes/argo/login/theme.properties
  - frontend/public/argo-mail.png
  - frontend/public/argo.svg
  - frontend/index.html
  - frontend/src/components/ArgoLogo.tsx
---

## Decided
The welcome email after passkey registration is Keycloak's built-in `email` events listener, limited to UPDATE_CREDENTIAL with `KC_SPI_EVENTS_LISTENER__EMAIL__INCLUDE_EVENTS` (deploy/compose*.yaml), and our template `themes/argo/email/{html,text}/event-update_credential.ftl` (subject `eventUpdateCredentialSubject`). Argo's backend has no SMTP and doesn't know when a passkey gets registered, so the email doesn't go through Argo. The portal link comes from the `ARGO_APPS_URL` env (`ARGO_APPS_DOMAIN` in .env.prod).
## Watch out
- The listener only sends if the user has `emailVerified=true`. A user who adds a second passkey gets the "welcome" again.
- `eventsListeners` in argo-realm.json is not applied to existing realms (import skips them): use `kcadm update realms/argo -s 'eventsListeners=["jboss-logging","email"]'`.
- At the end of the invite the info page ("Account aggiornato") has `skipLink` set: base info.ftl shows no link there. Our login/info.ftl adds the "Esplora le tue applicazioni" button in that case too.
- In e2e tests a user without lastName stops on VERIFY_PROFILE before the info page.
