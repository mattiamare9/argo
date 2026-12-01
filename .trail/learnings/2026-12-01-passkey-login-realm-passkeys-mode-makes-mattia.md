---
title: "Passkey login: realm passkeys mode makes the first page a one-click passkey sign-in; realm JSON changes need kcadm on existing realms"
author: Mattia
date: 2026-12-01
branch: main
cost: { minutes: 27, tokens: 97051 }
id: l-5544b037
scope: repo
status: active
src: agent
touches:
  - deploy/keycloak/argo-realm.json
  - deploy/keycloak/themes/argo/login/resources/css/argo.css
  - deploy/keycloak/themes/argo/login/resources/js/argo.js
  - deploy/keycloak/themes/argo/login/theme.properties
  - docs/HANDOFF.md
---

## Decided
- `webAuthnPolicyPasswordlessPasskeysEnabled: true` (Keycloak 26.8, feature PASSKEYS on by default):
  the username page gets "Accedi con Passkey" (no email needed) and passkey autofill on the email
  field. `themes/argo/login/resources/js/argo.js` makes it the primary button, and on the second
  page (after email) clicks the passkey button by itself unless an error alert is shown (no loop).
- Theme files carry `?v=N` in theme.properties: bump it when argo.css/argo.js change.
## Watch out
- `--import-realm` skips an existing realm: realm settings added to `argo-realm.json` must also be
  applied in production with kcadm (`update realms/argo -s ...`).
- Playwright tests that copy a virtual-authenticator credential into a new context must carry the
  updated signCount (WebAuthn.getCredentials after each login), or Keycloak rejects it as a cloned
  authenticator ("MaliciousCounterValueException"), which looks like a broken login.
- The account console (`/realms/argo/account`) as test target loops with conditional UI: use an
  OIDC auth URL with a dead 127.0.0.1 redirect and wait for the request carrying `code=`.
