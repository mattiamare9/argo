---
title: Le note delle app stanno in config.notes e il PATCH della config la sostituisce tutta
author: Mattia
date: 2026-12-17
branch: main
cost: { minutes: 26, tokens: 78840 }
id: l-754fb681
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/provisioning/router.py
  - backend/tests/provisioning/test_lifecycle.py
  - frontend/src/features/applications/ApplicationsPage.tsx
  - frontend/src/features/audit/AuditPage.tsx
  - frontend/src/features/employees/EmployeesPage.tsx
  - backend/app/modules/applications/service.py
---

## Decided
- Le note per app (colonna «Note» in frontend/src/features/applications/ApplicationsPage.tsx) stanno in `config.notes`, già ammesso per sso e manual in CONFIG_KEYS (backend/app/modules/applications/service.py): niente migrazione.
- La colonna «Online» usa la stessa query ["site", id] di Publishing.tsx, così si fa una sola richiesta per app.
- Il reinvio dell'invito (POST /api/provisioning/invitations/{id}/resend) chiama subito identity.send_enrollment da request.app.state.identity, senza job; vale solo per chi ha `employee.live`.

## Watch out
- PATCH /api/applications/{id} con `config` sostituisce l'intera config: bisogna mandare {...app.config, notes}, altrimenti si perdono url, apk_url e servizio.
- Nei test l'app non ha identity provider: per provare il reinvio si imposta `api._transport.app.state.identity = identity`.
