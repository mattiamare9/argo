---
title: "App access follows roles: one Keycloak group app-<slug> per internal app, reconciled by the worker"
author: Mattia
date: 2026-11-30
branch: main
cost: { minutes: 57, tokens: 660528 }
id: l-06791ab8
scope: repo
status: active
src: agent
touches:
  - docs/GUIDA_VPS.md
  - frontend/src/components/layout/AppLayout.tsx
  - frontend/src/features/dashboard/KeyBoard.tsx
  - frontend/src/features/employees/EmployeesPage.tsx
  - backend/migrations/versions/0012_roles.py
  - backend/tests/provisioning/test_roles.py
  - frontend/src/features/applications/ApplicationsPage.tsx
---

## Decided
- Roles (`roles`, `employee_roles`, migration 0012) mirror the boss's old PowerShell "pannello app": 9 roles, one per person in the UI but many-to-many in the DB (user asked to be ready for more). `admin` opens every internal app, as in the old panel.
- `employees.roles_chosen_at`: NULL = role still to choose (shown in "Da invitare" with "Prima il ruolo"); set with no roles = "Nessun ruolo" = not to invite (drawer under the list). This replaced the separate "Non invitare" toggle the user first approved.
- Invite requires a role (`grant_access` refuses otherwise): without one no app would open.
- Internal apps are `connector = "sso"`: no own accounts, no app.provision/deprovision steps; access = membership of Keycloak group `app-<slug>`. The matrix lives only in Argo (`application_roles`); oauth2-proxy in front of each app only checks its group.
- Propagation is by reconciliation, not triggers: `provisioning.reconcile_app_groups` runs every heartbeat (30 s) in the worker, compares desired groups with `app_group_requests` and starts an `access_update` run only for live people whose set changed. Role changes, matrix edits, app disabled all propagate without the applications/employees modules calling provisioning (module boundaries forbid it).
- `identity.sync_groups` is its own step (onboarding and resume), not inside `identity.provision`: a retry of provision re-sends the enrollment email.
- iam-owner can set roles (whoever invites chooses the role).

## Watch out
- The import file built from the boss's `utenti_accessi.json` contains emails: keep it out of the repo (`app.cli import-access`, GUIDA_VPS 6.5).
- Keycloak 26.8.2: service account can create groups and set membership; `GET /groups?search=&exact=true` verified in the integration test.
- The user wants the future Keys page "Mostra" to stay unlocked for a few minutes after one passkey confirmation, not one passkey per key.
