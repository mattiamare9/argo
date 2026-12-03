---
title: "Sopralluogo PWA: web-bridge.js re-implements the Android window.Android bridge; the Google key only works with the X-Android-* headers"
author: Mattia
date: 2026-12-03
branch: main
cost: { minutes: 149, tokens: 1199558 }
id: l-d0a5b399
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
  - backend/app/modules/apikeys/schemas.py
  - backend/tests/test_relay.py
  - frontend/src/features/keys/KeysPage.tsx
  - frontend/src/components/ui/select.tsx
  - deploy/proxy/Caddyfile
  - backend/app/modules/apikeys/models.py
  - backend/app/modules/apikeys/service.py
  - backend/migrations/versions/0016_chiavi_casella_graph.py
  - docs/GUIDA_VPS.md
---

## Decided
- The Sopralluogo APK (Java WebView + assets/www) became a PWA in the mattiamare9/sopralluoghi repo. app.js is kept as in 1.4. `app/web-bridge.js` provides the same `window.Android` (callbacks via `AndroidCb`) with browser APIs. Calls to api.anthropic.com, api.openai.com and places.googleapis.com are rewritten to `/argo-api/<claude|openai|google>/…`, and key headers are removed.
- The repo CI pushes `app/` to `/srv/apps/sopralluogo` via rrsync (like pev-app), so Argo shows it as "external".
- Lost compared with the APK: GPS sampling in the background (stops are only detected with the app open) and recording with the screen off (Wake Lock keeps it on). For these features the plan is Capacitor, not a manual WebView.
## Watch out
- The Google Places key from the APK is restricted to the Android app. From the VPS it returns 403 unless `X-Android-Package` and `X-Android-Cert` are sent. app.js sends them and the relay forwards them (they are not in DROP_REQUEST). Better to restrict it by the VPS IP in Google Cloud.
- The old APK keys can be extracted from the APK (AES derived from the signing cert, which is in the APK): rotate them.
