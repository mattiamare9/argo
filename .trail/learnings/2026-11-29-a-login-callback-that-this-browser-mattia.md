---
title: A login callback that this browser did not start redirects to /accesso-non-riuscito instead of a JSON 400
author: Mattia
date: 2026-11-29
branch: main
cost: { minutes: 6, tokens: 532895 }
id: l-83ba7886
scope: repo
status: active
src: agent
---

## Decided
- `GET /api/auth/callback` on `LoginRejected` (state cookie missing or different, attempt expired,
  bad nonce) answers 303 to `/accesso-non-riuscito` (`frontend/src/features/auth/LoginFailedPage.tsx`,
  outside RequireAuth) with "Accedi di nuovo"; the reason stays in the audit log.
- `LOGIN_ATTEMPT_TTL` is 30 min (Keycloak accessCodeLifespanLogin); with 10 min, an admin lingering
  on the passkey page came back without the `argo_login` cookie.
- Keycloak's icon-only "restart login" (`#reset-login`, circular arrows) is shown as the text
  "Cambia utente"/"Change user" (`login/messages/*.properties` + argo.css): its tooltip was
  clipped by the card's `overflow: hidden`.

## Tried and ruled out
- Automatic restart of the login on a failed callback: with cookies blocked it would loop forever.

## Watch out
- Real causes of the failure: login page open > TTL, login started in two tabs (the second
  overwrites the single state cookie), an old login page from history.
