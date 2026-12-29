---
title: "Un'app che deve distinguere i ruoli legge app-ruolo-<ruolo> da X-Auth-Request-Groups; Reminder pagamenti apre ai PM solo le loro fatture fornitori"
author: Mattia
date: 2026-12-29
branch: main
cost: { minutes: 108, tokens: 1464328 }
id: l-a6a90656
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/provisioning/service.py
  - backend/tests/provisioning/test_roles.py
  - deploy/restore-riunioni.sh
  - docs/GUIDA_VPS.md
  - backend/app/modules/apikeys/relay.py
  - backend/app/modules/apikeys/router.py
  - backend/tests/test_relay.py
  - deploy/caddy/Caddyfile
  - Makefile
  - deploy/backup.sh
---

## Decided
- `desired_groups` in `backend/app/modules/provisioning/service.py` aggiunge `app-ruolo-<slug del ruolo>` ai gruppi `app-<app>`: prima un'app sapeva solo se la persona poteva entrare, non con quale ruolo. Il prefisso `app-` serve perché `set_app_groups` allinea solo quei gruppi.
- Reminder pagamenti (repo a parte, `svc/app.py`: `gruppi_pm`, `PERCORSI_PM`): il Caddy del sito passa i gruppi in `X-Argo-Ruoli`; i PM vedono e approvano solo le fatture dei gruppi del loro ruolo (corsi, adempimenti; «corsi e adempimenti» a entrambi), richiesta di Giorgio del 29/12/2026. Beni, non rivenduti e da classificare restano ad Admin e Amministrazione.
- Regola chiusa per difetto: ruolo mancante o sconosciuto = 403, e un indirizzo nuovo del servizio nasce chiuso ai PM.
## Tried and ruled out
- Nascondere solo i menu nella pagina: le API restavano aperte, compreso l'invio di mail ai clienti.
- Elenco di e-mail dei PM nelle Impostazioni del Reminder: si disallinea quando un ruolo cambia in Argo.
## Watch out
- Ordine di pubblicazione: prima Argo, poi l'intestazione in Caddy, qualche minuto perché le sessioni si rinnovino (OAUTH2_PROXY_COOKIE_REFRESH 4m), infine l'app; al contrario restano fuori tutti.
- Chi spunta un ruolo nella matrice apre l'app intera se l'app non distingue i ruoli: controllarlo prima di dare l'accesso.
