---
title: A new app shows in the Argo portal only once its config has url; set it via applications.service.update inside argo-prod-api-1
author: Mattia
date: 2026-12-10
branch: main
cost: { minutes: 11, tokens: 28337 }
id: l-af48b272
scope: repo
status: active
src: agent
---

## Decided
An sso app created without config `url` (e.g. reminderpagamenti on 10/12) exists and grants the group, but the
portal does not list it. Set `config={"url": "https://<slug>.safetia.it", "servizio": "<svc>: ..."}` through
`app.modules.applications.service.update` (keeps the audit event), run with `docker exec -i argo-prod-api-1 python -`.
## Watch out
- Script must `import app.main` first, or the flush fails with NoReferencedTableError (application_roles -> roles).
- `update` commits, then `to_out` raises MissingGreenlet outside the API session (expire_on_commit): the change IS saved;
  check `applications.config` before retrying.
- `config` replaces the whole dict: pass url and servizio together.
