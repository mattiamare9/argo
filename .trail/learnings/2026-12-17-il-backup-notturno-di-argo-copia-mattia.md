---
title: "Il backup notturno di Argo copia anche i database SQLite delle app dai volumi Docker, ma resta sulla VPS"
author: Mattia
date: 2026-12-17
branch: main
cost: { minutes: 11, tokens: 50158 }
id: l-db331466
scope: repo
status: active
src: agent
touches:
  - deploy/backup.sh
  - backend/app/modules/apikeys/relay.py
  - backend/app/modules/apikeys/router.py
  - backend/app/modules/apikeys/schemas.py
  - backend/app/modules/apikeys/service.py
  - backend/tests/test_relay.py
  - frontend/src/features/keys/KeysPage.tsx
---

## Decided
- `deploy/backup.sh` (cron 02:30 on the VPS) also takes every `/var/lib/docker/volumes/*/_data/*.db` with SQLite's backup API (consistent while the app writes) into `app/<volume>/<file>.db` of the same encrypted archive. New apps with a `*-data` volume and a .db file are included without changes.
- Why: app history (e.g. Movimenti banca downloads in table `scarichi`) already survives restarts in its named volume, but was in no backup.

## Watch out
- `restore.sh` only restores the Postgres dumps; app databases are restored by hand: extract, stop the app, copy the .db back into its volume.
- Archives are written to /var/backups/argo on the VPS itself: they protect against a damaged database, not against losing the VPS. vendite.db (~24 MB) makes each archive ~3 MB, with no pruning.
