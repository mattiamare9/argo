---
title: "Il certificato HTTPS di Odoo è di Nehos: da qui non si rinnova, si controlla ogni giorno dal Reminder"
author: Mattia
date: 2026-12-28
branch: main
cost: { minutes: 17, tokens: 191768 }
id: l-0f936f96
scope: repo
status: active
src: agent
touches:
  - backend/app/modules/apikeys/relay.py
---

## Decided
- Odoo sta su `safetia-odoo.nehos.it`: DNS e server risultano di Nehos, quindi il rinnovo spetta a loro. Scaduto il 28/12/2026 alle 00:59 ora italiana: il ponte (`backend/app/modules/apikeys/relay.py`) risponde 502 con CERTIFICATE_VERIFY_FAILED.
- Il controllo sta nel repo reminderpagamenti (`_certificato` in `svc/automatico.py`, interruttore `auto_certificato`), non in Argo: lì esistono già orologio, storico contro i doppi invii e mail interne.
- Avvisi a 21, 7 e 1 giorno; se scaduto, uno al giorno finché non è rinnovato.
- Strada per dipendere meno da Nehos, da chiedere a loro: `odoo.safetia.it` con certificato a rinnovo automatico sul loro server.

## Tried and ruled out
- Disattivare la verifica del certificato nel ponte: nel corpo delle richieste passa la chiave di Odoo.
- Far passare Odoo dal nostro Caddy con un certificato nostro: il tratto VPS-Nehos resterebbe con quello scaduto.

## Watch out
- Un 502 di Odoo dal ponte può essere il certificato, non Odoo fermo: guardare il log dell'api.
- EduPLAN tiene gli importi dei pagamenti in imponibile, Odoo con cassa 4% e IVA 22% (× 1,2688): documento 2378, 80,00 contro 101,50.
