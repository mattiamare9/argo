---
title: "Odoo and Eduplanweb go through the relay read-only: Argo injects Odoo credentials into the JSON-RPC body and fetches the Eduplanweb token itself"
author: Mattia
date: 2026-12-10
branch: ponte-odoo-eplan
id: l-ff461a31
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
---

## Decided
- `backend/app/modules/apikeys/relay.py`: provider `odoo` accepts only POST `jsonrpc` with `execute_kw` and a method in
  `ODOO_READ` (search_read, read, search_count, fields_get, name_get); the app sends `args = [model, method, args, kwargs]`
  and `odoo_body` prepends db (`ODOO_DB = "safetia"`, as in the Reminder PowerShell script), uid (from `common.authenticate`,
  cached per key version) and the API key. Provider `eplan` gets a client_credentials token and allows only GET.
- Odoo URL and Eduplanweb token URL live in the key's `tenant_id` (https only, `HTTPS_URL` in service.py); the Odoo login
  email / Eduplanweb client id in `client_id`. Reason: reminderpagamenti-svc must read Odoo/Eplan without ever holding keys.
## Watch out
- The old keys «Odoo · chiave API» and «EduPLANWeb · API» have no provider: they must be edited (provider, address, user)
  before the relay can use them. The Reminder script only ever reads Odoo (search_read/read); keep writes out.
- In Odoo the custom model `ct.invoice.notice` uses payment_state `no_paid` (not `not_paid` like account.move).
