---
title: Hand edits in /root/argo on the VPS make every Argo deploy fail until they are undone
author: Mattia
date: 2026-12-10
branch: ponte-odoo-eplan
id: l-1249bc26
scope: repo
status: active
src: agent
touches:
  - deploy/proxy/compose.yaml
---

## Watch out
The `images` workflow deploys with `git checkout <sha>` in /root/argo on the VPS. A file edited by hand there
(on 10/12 `deploy/proxy/compose.yaml`, adding OAUTH2_PROXY_CSRF_EXPIRE) makes checkout abort with
"Your local changes would be overwritten": deploy fails silently for every later push (two in a row that day).
Fix: if `git diff` on the VPS matches what is already on main, `git checkout -- <file>` there and rerun the failed job
(`gh run rerun <id> --failed`). Never leave hand edits in /root/argo: commit them to the repo first.
`deploy/.env.prod` is untracked and does not block checkout.
