---
title: "On the VPS, containers cannot reach the server's own public IP: oauth2-proxy finds login.safetia.it via a Docker network alias on Caddy"
author: Mattia
date: 2026-12-01
branch: main
cost: { minutes: 17, tokens: 338089 }
id: l-0aa477f4
scope: repo
status: active
src: agent
touches:
  - backend/app/main.py
  - backend/app/modules/apikeys/relay.py
  - backend/app/modules/applications/router.py
  - backend/app/modules/applications/schemas.py
  - backend/app/modules/sessions/__init__.py
  - backend/app/modules/sessions/bearer.py
  - backend/tests/test_portal.py
  - deploy/proxy/Caddyfile
  - deploy/proxy/compose.yaml
  - deploy/proxy/portal/index.html
---

## Tried and ruled out
- oauth2-proxy (`apps-login`) doing OIDC discovery on https://login.safetia.it from the `proxy`
  network: connection to the VPS public IP times out (ufw: deny routed), container restart loop,
  Caddy answers 502 on every app. Hairpin through the public IP is not available.
## Decided
- `deploy/proxy/compose.yaml`: Caddy gets the network alias `${ARGO_AUTH_DOMAIN}`, so inside
  Docker the auth domain resolves to Caddy itself and TLS still matches the real certificate.
## Watch out
- `/root/argo` on the VPS is a detached checkout driven by `deploy/deploy.sh <sha>` after CI; it
  recreates the Argo containers (about a minute of 502). The front proxy is NOT restarted by it:
  after changing `deploy/proxy/*`, run `docker compose up -d` in `deploy/proxy` (the Caddyfile is a
  single-file bind mount, so a git update is not seen until the container is recreated).
