---
title: "Front proxy: after a Caddyfile change, plain 'docker compose up -d' does nothing; use --force-recreate caddy"
author: Mattia
date: 2026-12-09
branch: main
cost: { minutes: 1, tokens: 1597 }
id: l-47eb4e29
scope: repo
status: active
src: agent
touches:
  - deploy/proxy/compose.yaml
---

## Decided
- To load a changed `deploy/proxy/Caddyfile` on the VPS (stack in `deploy/proxy/compose.yaml`), run
  `docker compose up -d --force-recreate caddy` in that folder via `ssh safetia`. All sites drop for a few seconds.
## Tried and ruled out
- `docker compose up -d` alone: compose sees no config change and leaves Caddy on the old file
  (single-file bind mount keeps the old inode after the git checkout). Check with
  `docker compose exec -T caddy grep <new line> /etc/caddy/Caddyfile`.
## Watch out
- A deploy that touches `deploy/keycloak/themes` recreates Keycloak (~30 s): meanwhile oauth2-proxy's
  backend logout returns 502 and that "Esci" does not close the Keycloak session.
- The production dashboard is accessi.safetia.it (ARGO_DOMAIN), not argo.safetia.it.
