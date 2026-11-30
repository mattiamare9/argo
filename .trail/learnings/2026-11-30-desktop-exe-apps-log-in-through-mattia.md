---
title: "Desktop .exe apps log in through the public Keycloak client argo-desktop: loopback redirect, offline token, same rules as the PWA"
author: Mattia
date: 2026-11-30
branch: main
cost: { minutes: 42, tokens: 437287 }
id: l-bd8ad4a8
scope: repo
status: active
src: agent
touches:
  - deploy/proxy/Caddyfile
  - docs/GUIDA_VPS.md
  - ".github/workflows/ci.yml"
  - Makefile
  - deploy/keycloak/apps-client.sh
  - deploy/proxy/.env.example
  - deploy/proxy/compose.yaml
  - deploy/proxy/www/.gitkeep
  - docs/HANDOFF.md
  - backend/app/main.py
---

## Decided
- `.exe` apps (first: CatturaPagine, repo cattura-schermate) use the public client `argo-desktop`
  (created by `deploy/keycloak/apps-client.sh`): auth code + PKCE, system browser for the passkey,
  redirect `http://127.0.0.1:<free port>/` caught with a raw TcpListener (no HttpListener URL ACL).
  Keycloak 26 accepts any port with redirectUris `http://127.0.0.1/*` and rejects other hosts (tested).
- Scope `openid offline_access`: the daily check is a refresh_token call, no browser. The token is
  stored DPAPI-encrypted in `%LOCALAPPDATA%\Safetia\Argo\<app>.json`. Groups read from the ID
  token (it comes straight from Keycloak over TLS, so no signature check).
- Outcomes map like pev-app `accessGuard.ts`: groups lacks app-<slug> = denied (2 in a row lock),
  400/401 from the token endpoint (revoked, user disabled) = login, network/5xx = offline (7 days).
## Watch out
- CatturaPagine's CI publishes a release on every push to `main`: merge the login only after the
  users have Argo accounts with passkeys and the role for `catturapagine`, or they are locked out.
- The exe needs the WindowsDesktop SDK: build in `mcr.microsoft.com/dotnet/sdk:8.0` (Ubuntu's
  dotnet package lacks it).
