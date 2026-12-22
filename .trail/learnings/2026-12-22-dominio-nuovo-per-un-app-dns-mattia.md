---
title: "Dominio nuovo per un'app: DNS, poi app in Argo con import-access; se il certificato era già fallito serve caddy reload --force"
author: Mattia
date: 2026-12-22
branch: main
cost: { minutes: 11, tokens: 139055 }
id: l-7921e382
scope: repo
status: active
src: agent
touches:
  - backend/app/cli.py
  - backend/app/modules/applications/router.py
  - backend/app/modules/applications/schemas.py
  - backend/app/modules/applications/service.py
  - backend/tests/applications/test_site.py
  - frontend/src/features/applications/ApplicationsPage.tsx
  - frontend/src/features/applications/Publishing.tsx
---

## Decided
- Il dominio sta sotto il nome dell'app (componente `Domain` in frontend/src/features/applications/Publishing.tsx), non in una colonna: la tabella dei ruoli è già larga e la colonna App resta ferma nello scorrimento.
- `domain` lo calcola il backend (`_domain` in backend/app/modules/applications/service.py): host di `config.url`, altrimenti `<slug>.<apps_parent_domain>`. Non si scrive `config.url` sulle app mai pubblicate: lo imposta la prima pubblicazione.
- App nuove in produzione: `python -m app.cli import-access file.json` dentro argo-prod-api-1, con `roles: []` (solo admin). Il certificato on demand arriva alla prima apertura.

## Watch out
- `import-access` su un'app già esistente ne sostituisce i ruoli: elencare solo le app nuove.
- I domini con un file in deploy/proxy/sites (es. vendite) non usano on demand: se il DNS mancava, Caddy ritenta con attese lunghe. Creato il DNS: `docker exec proxy-caddy-1 caddy reload --force --config /etc/caddy/Caddyfile`; per vendite il certificato è arrivato in pochi secondi.
- `list_applications` del service è usata anche da backend/app/cli.py, non solo dal router.
