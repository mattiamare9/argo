# Handoff – stato del progetto al 2026-11-21

Documento di partenza per la prossima sessione. Leggi questo, poi `README.md`,
`ARCHITECTURE.md` e `docs/DECISIONI_AUTONOME.md`. Le decisioni stabili sono negli ADR
(`docs/adr/`), le regole di interfaccia in `frontend/DESIGN.md` e `frontend/PRODUCT.md`.

## Cos'è Argo, in una frase

IAM per una piccola azienda (10–30 persone): il titolare aggiorna l'elenco dei dipendenti,
un agent on-premise lo legge, il backend calcola chi entra ed esce, un worker crea,
disattiva e riattiva gli account (Keycloak, app via SCIM o passo manuale) e chiude le sessioni.

## Stato

| Area | Stato |
|---|---|
| Fasi 0–3 (fondamenta, login passkey, dipendenti + Sync Agent, provisioning) | Complete, verificate dal vivo |
| Fase 5 (applicazioni) | Registro app + connettori manuale e SCIM 2.0. Mancano VPN e logout delle app custom |
| Fase 7 (produzione) | compose.prod, Caddy HTTPS, ruolo DB `argo_app`, backup/restore verificati, CI/CD, limite richieste, monitoraggio. **Mai avviata su una VPS reale** |
| Fase 4 (dispositivi, mTLS) | Rimandata: proposta di non farla nel primo rilascio |
| Dashboard | Panoramica (linea dei servizi + quadro chiavi), Dipendenti, Sincronizzazione (con chiavi agent), Operazioni, Applicazioni, Registro |
| Email | Tema Argo; Microsoft 365 via OAuth2 configurabile, non ancora collegato |

Test: backend ~125 (pytest su PostgreSQL), sync-agent 24, E2E passkey con autenticatore
virtuale (`e2e/`). CI e immagini multi-arch (amd64 + arm64) verdi su GitHub.

## Come riprendere

```bash
make dev-db            # o: make dev-idp per Keycloak + Mailpit (~500 MB)
make dev-api           # migrazioni + API su :8000
make dev-worker        # job di provisioning
make dev-web           # dashboard su http://localhost:5173 (sempre localhost, mai 127.0.0.1)
make ci                # stesse verifiche della CI
```

Primo accesso in sviluppo: `cd backend && uv run python -m app.cli bootstrap-admin ...`,
poi il link in Mailpit (http://127.0.0.1:8025). Test E2E: `cd e2e && npm run passkey`.

## Prossimi passi, in ordine

1. **Risposte del titolare** (`docs/DOMANDE_TITOLARE.md`): sbloccano la produzione.
2. **Fonte dipendenti EduPLANWeb**: fatta (`sync-agent/argo_agent/sources/eduplan.py`, container
   `sync-agent` sulla VPS, codici `edu-<Id>`). Accessi solo su invito del titolare
   (Dipendenti → "Da invitare"); cambio nome di chi ha accesso = sospensione + decisione.
   Da fare: segnalazione in dashboard degli account esclusi, eventuale tasto "Sincronizza ora".
   **Ruoli e app interne** (migrazione 0012): ruolo per persona (il modello ne ammette più di
   uno), matrice app↔ruoli, gruppi Keycloak `app-<slug>` riallineati dal worker
   (`provisioning.reconcile_app_groups`). Import dal vecchio pannello: `app.cli import-access`
   (GUIDA_VPS 6.5). Fatti anche: pagina Chiavi (migrazione 0013, "Mostra" aperto 10 minuti da
   una conferma passkey `confirm=1` → `auth_time`), portinaio oauth2-proxy `apps-login` nel
   proxy (client `argo-apps` da `deploy/keycloak/apps-client.sh`, snippet Caddy `argo_login`,
   verificato end-to-end in sviluppo con passkey virtuale: gruppo giusto 202, altro 403).
   pev-app (repo piantine, `main`): build `build:argo` = PWA con controllo periodico
   (segnaletica.safetia.it). CatturaPagine (repo cattura-schermate, branch `argo-login`, non
   ancora su `main` perché la release blocca chi non ha l'account): login Argo all'avvio con
   client pubblico `argo-desktop` (PKCE, ritorno su 127.0.0.1, token offline cifrato DPAPI),
   verificato contro Keycloak di sviluppo con passkey virtuale. **Ponte delle chiavi**
   (`apikeys/relay.py`, migrazione 0014): `/api/relay/<app>/<claude|openai|enablebanking>/...`,
   token Keycloak verificato con userinfo + gruppo `app-<app>` + chiave con l'app in "Usata da";
   le webapp ci arrivano da `/argo-api/*` del loro dominio (snippet `argo_login`, token dal
   portinaio), gli exe con `ArgoLogin.AccessToken`. Verificato con token vero → Anthropic.
3. **VPS Aruba** (195.231.64.149): Argo in produzione su accessi.safetia.it / login.safetia.it,
   deploy automatico attivo, backup notturno, monitoraggio. `sync-agent` attivo, matrice
   importata (19 app, 21 persone). SSH solo con chiave (`/etc/ssh/sshd_config.d/10-argo.conf`).
   Manca il backup fuori dalla VPS (~100 KB cifrati al giorno). Portinaio acceso,
   segnaletica.safetia.it (pev-app, aggiornata dal CI di piantine con una chiave rrsync limitata
   alla sua cartella) e portale app.safetia.it online. L'account Keycloak `admin` (amministratore
   tecnico, non è un dipendente) ha i gruppi app-* messi a mano con kcadm il 1/12: il worker non
   lo gestisce, un'app nuova va aggiunta anche a lui.
4. **Email Microsoft 365**: app Entra ID con `SMTP.SendAsApp` (`DEPLOYMENT.md`, sezione Email).
5. **linkpagamenti (da fare, non ora)**: richiesta del titolare: "pagina web safetia.it da
   richiamare per ottenere il link per i pagamenti alla banca UniCredit, che scade dopo 10 minuti
   e va generato quando viene creato il pagamento". È l'app `linkpagamenti` della matrice (ruoli
   Admin e Amministrazione; API indicate: Enable Banking, Odoo, EduPLANWeb documenti fiscali).
   Prima di partire servono: documentazione e credenziali di test del POS virtuale UniCredit;
   quale programma crea il pagamento e chiama la pagina; dove va il link (email al cliente?).
   Probabile forma: endpoint sulla VPS dietro il portinaio o col token di ArgoLogin, che chiede
   il link a UniCredit con la chiave salvata in Argo (ponte delle chiavi, nuovo servizio).
6. Dopo: conservazione dei log, connettori per i programmi reali, eventuale VPN.

## Cose che non sono ovvie (lette sul campo)

- Keycloak 26.8: l'Admin API vuole lo scope `kc-admin-api` sul service account (senza: 401).
- Keycloak 26: attributi utente non dichiarati vengono scartati → username = employee_id (ADR-021).
- WebAuthn non accetta IP come dominio: Keycloak va raggiunto via `localhost` in sviluppo.
- Il realm si importa solo se non esiste: dopo modifiche a `argo-realm.json` in sviluppo,
  elimina il realm e riavvia Keycloak (gli utenti di sviluppo si perdono: rifai bootstrap).
- In produzione issuer pubblico ≠ URL interno di Keycloak (`ARGO_KEYCLOAK_PUBLIC_URL`).
- Un passo "account non trovato" non è un successo: diventa manuale (revisione di sicurezza).
- Ogni passo del worker ricontrolla lo stato attuale del dipendente: un retry vecchio non
  annulla un cambio più recente.
- Le email passano da `kcSanitize`: lo stile va in `template.ftl`, non nei messaggi.
- Learnings della sessione: `.trail/learnings/` (trail è inizializzato).

## Servizi lasciati accesi sulla macchina di sviluppo

API (:8000), worker, Vite (:5173), container `argo-postgres-1`, `argo-keycloak-1`,
`argo-mailpit-1`. Per fermare: `docker compose -f deploy/compose.yaml --profile idp down`
e chiudere i processi. Dati di prova nel DB di sviluppo: dipendenti 1001–1006, app manuale
"FatturaFacile", un passo manuale aperto e uno fallito (impostato a mano per le catture).
