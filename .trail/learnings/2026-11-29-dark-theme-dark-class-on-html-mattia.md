---
title: "Dark theme: .dark class on <html> from localStorage via public/theme.js (CSP blocks inline scripts); login follows the device"
author: Mattia
date: 2026-11-29
branch: main
cost: { minutes: 20, tokens: 136278 }
id: l-135ccc77
scope: repo
status: active
src: agent
touches:
  - backend/app/cli.py
  - backend/app/core/config.py
  - backend/app/modules/employees/__init__.py
  - backend/app/modules/employees/models.py
  - backend/app/modules/employees/repository.py
  - backend/app/modules/employees/router.py
  - backend/app/modules/employees/schemas.py
  - backend/app/modules/employees/service.py
  - backend/app/modules/identity/keycloak_adapter.py
  - backend/app/modules/identity/ports.py
---

## Decided
- Dashboard themes: tokens in `frontend/src/index.css` (`:root` light, `.dark` violet ink, every
  text pair ≥4.5:1). `dark:` is bound to the `.dark` class (`@custom-variant dark`), not to
  `prefers-color-scheme`. Choice saved in localStorage `argo-theme` (`src/lib/theme.ts`,
  `PillSwitch` in `UserMenu`); first visit follows the device.
- The pre-paint theme script is `frontend/public/theme.js`, an external file: production Caddy
  CSP is `default-src 'self'`, so an inline `<script>` in index.html would be blocked.
- Keycloak login: `darkMode=true` and `argo.css` redefines its `--argo-*` variables under
  `:root.pf-v5-theme-dark`; it follows the device scheme (other domain, cannot read the
  dashboard choice). IT/EN pill restyled after residenceOS `mobile/src/components/LanguageSwitch.tsx`.

## Watch out
- A new colour must be a token in both blocks; hard-coded values break the dark theme
  (the board recess and pill lift are tokens too: `--board-recess`, `--pill-lift`).
- PatternFly dark gives neutral-gray inputs: `--pf-v5-c-form-control--BackgroundColor` is set
  to `--argo-field` in argo.css.
