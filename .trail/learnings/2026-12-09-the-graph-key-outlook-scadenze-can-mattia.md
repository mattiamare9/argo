---
title: "The Graph key «Outlook scadenze» can send mail but cannot read the scadenze@ mailbox (Microsoft returns 403)"
author: Mattia
date: 2026-12-09
branch: main
cost: { minutes: 25, tokens: 326018 }
id: l-89309441
scope: repo
status: active
src: agent
touches:
  - deploy/keycloak/service-client.sh
  - backend/app/modules/apikeys/relay.py
---

## Decided
On 2026-12-09, statolavoratori was added to the used_by list of the keys «Outlook scadenze» (graph) and «sms» (cm), for the presenze-svc services. The change went through apikeys service.update, so it is recorded in the audit log.

## Watch out
- Through the relay, a GET on graph/v1.0/users/scadenze@safetia.it/mailFolders/... returns 403 ErrorAccessDenied from Exchange.
- sendMail returns 202, so the Azure app has send permission only.
- The concern that "every user of the app can read the mailbox" (backend/app/modules/apikeys/relay.py check_scope) does not hold for this key. Check again if the key's permissions change.
