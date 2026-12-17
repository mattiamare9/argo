---
title: "Anteprima del frontend prima del push: vite dev con un finto /api su :8000, non serve tutto lo stack"
author: Mattia
date: 2026-12-17
branch: main
cost: { minutes: 10, tokens: 68885 }
id: l-d6900ce6
scope: repo
status: active
src: agent
touches:
  - frontend/src/components/ui/dialog.tsx
  - frontend/src/features/keys/KeysPage.tsx
  - backend/app/modules/apikeys/relay.py
  - backend/app/modules/apikeys/schemas.py
  - backend/tests/test_relay.py
  - frontend/vite.config.ts
---

## Decided
- Mattia wants to see UI changes before the push (a push to main deploys to production). The quick way: a small throwaway Python server on 127.0.0.1:8000 (where `frontend/vite.config.ts` proxies `/api`) that answers `/api/auth/me` (roles ["iam-owner"]), `/api/applications` and the page's own endpoints with mock JSON, plus `npm run dev` in frontend/. He opens http://localhost:5173/<page>. Keep the mock in the scratchpad, not in the repo.
- Dialogs: `frontend/src/components/ui/dialog.tsx` (shadcn base-nova, added with `npx shadcn add dialog`); the "Close" label is translated to "Chiudi".

## Tried and ruled out
- The full stack (make dev-db/dev-idp/dev-api) is overkill for checking a layout.

## Watch out
- Python Playwright on this machine is ahead of the downloaded browsers: launch with `executable_path="/usr/bin/google-chrome"` for screenshots.
- Passkey, «Mostra» and anything else that needs real Keycloak don't work with the mock.
