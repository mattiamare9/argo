---
title: Argo grants access only when the owner invites; a renamed account with access is suspended until the owner decides
author: Mattia
date: 2026-11-28
branch: main
cost: { minutes: 28, tokens: 426841 }
id: l-098fef49
scope: repo
status: active
src: agent
---

## Decided
- Sync only records employees. `identity.provision` (account + passkey email) runs only from
  `provisioning.invite` (Dipendenti → "Da invitare" → Invita, `POST /api/provisioning/invitations`).
  `ARGO_SEND_INVITES` and `app.cli send-invites` were removed.
- Employee access: `access_granted_at` + `name_review_from` (migration 0011). "Live" access =
  ACTIVE + granted + no review (`Employee.live`). Handler guard (`provisioning/handlers.py`):
  steps that open access run only if live, steps that close it only if not live.
- Leaving clears the grant; returning people go back to "Da invitare" (no auto-reactivation).
  Leaving without Argo access still gets `app.deprovision` reminders for registered apps.
- First/last name change (casefold, spaces collapsed) on a live account = `ChangeKind.RENAMED`
  → run "suspension" (disable + logout + revoke dashboard). Owner decides via
  `POST /api/provisioning/name-reviews/{id}`: same person → "resume"; different → back to invite.
- Every invite calls `reset_credentials` first: a reassigned EduPLANWeb account never lets the
  previous person in with their old passkey.

## Watch out
- Keycloak rejects usernames shorter than 3 chars (`error-invalid-length`), and username =
  employee_id: EduPLANWeb ids are sent as `edu-<Id>` for this reason.
- Migration 0011 grants access to every pre-existing ACTIVE employee (old behaviour).
