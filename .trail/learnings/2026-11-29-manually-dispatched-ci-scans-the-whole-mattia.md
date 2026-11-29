---
title: Manually dispatched CI scans the whole git history with gitleaks; push runs only the new commits
author: Mattia
date: 2026-11-29
branch: main
cost: { minutes: 7, tokens: 27296 }
id: l-89de0f20
scope: repo
status: active
src: agent
touches:
  - frontend/vite.config.ts
  - ".gitleaksignore"
---

## Decided
- `.gitleaksignore` holds one fingerprint: the empty `ARGO_SECRETS_KEY=` in
  `deploy/.env.prod.example` (commit c11e61b), where the generic-api-key rule spans the newline
  and takes the next line as the key. Not a secret.
- `frontend/vite.config.ts` never inlines fonts (`assetsInlineLimit`): production Caddy CSP is
  `font-src 'self'` and blocks `data:` fonts (a small Hanken Grotesk subset was being inlined).

## Watch out
- gitleaks-action scans only the pushed range on `push`, but `git log --all` on
  `workflow_dispatch`: a manual rerun can fail on old history that push runs never saw.
- `startup_failure` with "workflow file issue" and no jobs on 2026-11-29 was a GitHub Actions
  outage (githubstatus.com: degraded), not our YAML: check the status page before editing workflows.
