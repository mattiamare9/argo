---
title: "With realm passkeys on, a second REQUIRED passkey step asks for the PIN twice; gate it with Condition - credential"
author: Mattia
date: 2026-12-01
branch: main
cost: { minutes: 1, tokens: 1294 }
id: l-ee2d1614
scope: repo
status: active
src: agent
touches:
  - deploy/keycloak/passkey-flow.sh
---

## Decided
- Flow `argo passkey`: Username Form, then the CONDITIONAL sub-flow `argo passkey se non usata`
  (Condition - credential webauthn-passwordless, included=false + WebAuthn Passwordless), because
  with passkeys mode the Username Form already signs in with the passkey and the old REQUIRED
  passkey step made people confirm PIN/fingerprint twice. Built by `deploy/keycloak/passkey-flow.sh`.
## Watch out
- kcadm: new executions all get priority 0, so raise-priority does nothing; a PUT with only
  id+priority fails with unknown_error, so the script sends the full execution object.
- Each kcadm call starts a JVM (~4 s), so the script takes minutes; it is not hung.
- "Esci" linking to Keycloak's logout page without id_token_hint fails with "Disconnessione
  fallita"; `OAUTH2_PROXY_BACKEND_LOGOUT_URL` with `{id_token}` closes the Keycloak session instead.
- Browsers fetch the PWA manifest without cookies, so behind forward_auth it must be exempt,
  otherwise Chrome never offers installation.
