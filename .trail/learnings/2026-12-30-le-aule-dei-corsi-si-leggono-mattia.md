---
title: Le aule dei corsi si leggono da EduPLAN con GET corsi/lezioni; Cowork può leggere solo quello (EPLAN_SOLO)
author: Mattia
date: 2026-12-30
branch: main
cost: { minutes: 11, tokens: 275544 }
id: l-f9f5171e
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
  - backend/tests/test_relay.py
---

## Decided
- `EPLAN_SOLO` in `backend/app/modules/apikeys/relay.py`: Cowork legge solo `corsi/lezioni`, because la chiave EduPLAN apre anche le anagrafiche.
- L'aula sta in `modalitaErogazione[].aula`, non nella lezione. Vera: «RO SAFETIA SRL AULA 1 …»; AULA10*, 11*, 12* sono di scorta e non occupano.
- Cowork somma EduPLAN e calendario formazione@: il 30/12/2026 non coincidevano, in entrambe le direzioni.
## Watch out
- `corsi/lezioni` dà al massimo 100 righe anche chiedendone 1000, e risponde 404 alla pagina dopo l'ultima.
- Gli stati comprendono ANNULLATA: da scartare.
