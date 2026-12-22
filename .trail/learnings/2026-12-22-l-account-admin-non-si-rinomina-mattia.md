---
title: "L'account admin non si rinomina in edu-58: la scheda si collega con own_account (link-account)"
author: Mattia
date: 2026-12-22
branch: main
cost: { minutes: 13, tokens: 147589 }
id: l-4b17cc99
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
  - backend/tests/test_relay.py
---

## Decided
- L'account Keycloak `admin` è dell'unico sviluppatore e non deve poter perdere privilegi. La sua
  scheda EduPLANWeb (`edu-58`, stessa email) ha `employees.own_account = "admin"` (migrazione 0017):
  `access` vale `own`, quindi niente «Invita», nessuna chiusura per uscita o cambio nome, e
  `reconcile_app_groups` gli dà sempre tutte le app interne, anche quelle nuove.
- Si imposta solo da CLI: `python -m app.cli link-account --employee-id … --account …`.

## Tried and ruled out
- Rinominare `admin` in `edu-58`: legherebbe l'account a EduPLANWeb (un'uscita o un nome cambiato
  per errore lo disattivano) e un nuovo invito cancellerebbe la passkey (`reset_credentials`).
- Annullare solo l'invito: la persona torna «Da invitare» e il titolare la reinvita.

## Watch out
- Invito a chi ha già un account con la stessa email = `POST /users: HTTP 409` (Keycloak cerca per
  username, ma l'email è unica) e poi `UserNotFound` sui permessi delle app.
- In `provisioning/handlers.py` il job di un account proprio passa solo se è `identity.sync_groups`.
