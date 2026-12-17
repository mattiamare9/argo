---
title: "Keycloak 'cookie non trovato': pagina di login riaperta senza i cookie di sessione; error.ftl + argo.js tornano all'app da soli"
author: Mattia
date: 2026-12-17
branch: main
cost: { minutes: 13, tokens: 22728 }
id: l-8a691f20
scope: repo
status: active
src: agent
touches:
  - deploy/keycloak/themes/argo/login/error.ftl
---

## Decided
- L'errore Keycloak cookieNotFoundMessage («Il cookie non è stato trovato») compare quando si invia un modulo di login rimasto aperto dopo la chiusura del browser: AUTH_SESSION_ID e KC_RESTART sono cookie di sessione e spariscono. I cookie di terze parti non c'entrano (Keycloak è sul dominio stesso).
- deploy/keycloak/themes/argo/login/error.ftl copia l'error.ftl base di Keycloak 26.8.2 e marca con data-argo-auto il link #backToApplication solo se message.summary == msg("cookieNotFoundMessage"); argo.js lo segue da solo (location.replace), al massimo una volta al minuto (sessionStorage), così con i cookie bloccati non va in loop.

## Watch out
- Il realm non salva gli eventi (events_enabled=false) e il container Keycloak viene ricreato a ogni cambio di tema: i log di giorni passati non ci sono, la causa si deduce.
- Aggiornando Keycloak, ricontrollare che error.ftl sia ancora allineato al base (theme/base/login/error.ftl nel jar keycloak-themes).
