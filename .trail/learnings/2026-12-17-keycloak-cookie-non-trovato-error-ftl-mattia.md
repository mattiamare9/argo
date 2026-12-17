---
title: "Keycloak 'cookie non trovato': error.ftl torna all'app (baseUrl) o al portale; i client delle app non hanno baseUrl"
author: Mattia
date: 2026-12-17
branch: main
cost: { minutes: 11, tokens: 17553 }
id: l-fa23cad9
scope: repo
status: active
replaces: l-8a691f20
src: agent
touches:
  - deploy/keycloak/themes/argo/login/error.ftl
  - deploy/keycloak/themes/argo/login/resources/js/argo.js
  - deploy/keycloak/themes/argo/login/theme.properties
---

## Decided
- cookieNotFoundMessage («Il cookie non è stato trovato») compare quando si invia un modulo di login rimasto aperto dopo la chiusura del browser: AUTH_SESSION_ID e KC_RESTART sono cookie di sessione. I cookie di terze parti non c'entrano.
- deploy/keycloak/themes/argo/login/error.ftl (copia del base di Keycloak 26.8.2) marca #backToApplication con data-argo-auto solo per quell'errore; argo.js lo segue, al massimo una volta al minuto (sessionStorage) per non andare in loop con i cookie bloccati.
- Se il client non ha baseUrl il link punta a properties.argoAppsUrl (ARGO_APPS_URL, il portale), come fa info.ftl.

## Watch out
- Nel realm argo solo account/account-console/security-admin-console hanno baseUrl: argo-apps, argo-dashboard e svc-* no, quindi senza il ripiego la pagina d'errore di Keycloak non mostra nessun link.
- Prova senza browser: POST a https://login.safetia.it/realms/argo/login-actions/authenticate?client_id=<client>&ui_locales=it senza cookie mostra la pagina d'errore.
- Il realm non salva gli eventi (events_enabled=false) e il container Keycloak viene ricreato a ogni cambio di tema: i log dei giorni passati non ci sono.
