# ADR-024 – EduPLANWeb e Odoo: dal ponte solo i servizi, mai le persone

**Stato:** Accettato
**Origine:** 2026-12-25, preparando la chat dei dipendenti e l'invito dei collaboratori esterni.

## Decisione

1. `backend/app/modules/apikeys/relay.py`: per `eplan`, `odoo` e `odooweb` (`SOLO_SERVIZI`) il ponte
   accetta solo gli utenti di servizio di Keycloak (`service-account-…`, creati da
   `deploy/keycloak/service-client.sh`). Il token di una persona riceve 403, amministratori compresi.
2. "Usata da" di quelle chiavi elenca solo le app che le usano davvero.

| Chiave (servizio) | Prima | Dopo |
|---|---|---|
| `eplan` | adempimenti, appunti, chichiama, corsi, cowork, flussolavoro, linkpagamenti, marketing, movimentibanca, pianofinanziario, reminderpagamenti, riunioni, scanner, social, sopralluogo, vendite | reminderpagamenti, vendite |
| `odoo` | cowork, flussolavoro, linkpagamenti, movimentibanca, pianofinanziario, reminderpagamenti | reminderpagamenti |
| `odooweb` | cowork, flussolavoro, linkpagamenti, movimentibanca, pianofinanziario, reminderpagamenti | reminderpagamenti |

**Aggiornamento 2026-12-28.** Unica scrittura ammessa verso `eplan`: `POST leads`, solo dall'app `chichiama`
(`EPLAN_POST` in `relay.py`), per il box «Nuovo contatto» chiesto da Giorgio. Una scrittura non si ripete mai
dopo un errore di rete. `chichiama` va aggiunta a "Usata da" della chiave `eplan`.

## Motivazione

- Queste chiavi vedono i dati di tutta l'azienda e il ponte non può sapere chi deve vedere cosa:
  lo decide il servizio dell'app, che conosce i ruoli.
- Nessuna app le chiamava dal browser. Verificato su: codice di tutti i repository e di tutti i rami,
  servizi e pagine sulla VPS, app Android, sorgenti dei programmi Windows, registro del ponte
  (7.210 chiamate, tutte di `svc-reminderpagamenti` e `svc-vendite`).
- ChiChiama legge EduPLANWeb con un accesso proprio (sito, non API) e non passa da questa chiave.

Limiti della verifica: il registro copriva poche ore di un giorno festivo (si azzera a ogni
pubblicazione) e un programma Windows non consegnato non si può vedere.

## Conseguenze

- Un'app nuova che vuole EduPLANWeb o Odoo ha bisogno di un suo servizio: `service-client.sh`, poi
  l'app in "Usata da". La sola spunta non basta più.
- Come accorgersi di un uso sfuggito: l'app riceve `403 … si usa solo dal servizio dell'app` oppure
  `403 Nessuna chiave … è assegnata`. Il primo caso è anche nel registro, con persona e app:

  ```bash
  docker logs argo-prod-api-1 2>&1 | grep "ponte negato"
  ```

## Tornare indietro

I due passi sono indipendenti: annullare solo quello che serve. Non ci sono migrazioni del database e
nessuna chiave è stata cambiata. Tutti i comandi sulla VPS.

Provato in produzione il 2026-12-25: applicato, ripristinato con il passo A (tabella `api_keys` identica
a prima: assegnazioni, chiavi cifrate, indirizzi) e riapplicato. Il passo B non è stato provato in
produzione; l'immagine precedente è sul registro. Dopo il blocco e dopo ogni applicazione (non dopo il
ripristino, dove è stata confrontata solo la tabella) Reminder pagamenti ha letto
EduPLANWeb, Odoo e un PDF, Vendite ha letto EduPLANWeb, ChiChiama ha cercato un numero.

**A. Un'app non ha più la chiave** (`Nessuna chiave … è assegnata`): Argo → Chiavi → la chiave →
"Usata da" → spuntare l'app. Per rimettere tutto com'era il 25/12:

```bash
cd /root/argo/deploy
docker exec -i argo-prod-api-1 python -c "$(cat assegnazioni.py)" \
  < /root/backup-chiavi/assegnazioni-2026-12-25.json
```

Il file contiene id, nome e app di ogni chiave, nessun segreto. Riporta indietro **tutte** le chiavi:
se nel frattempo ne sono state assegnate altre, usare la pagina Chiavi. Se il file mancasse, vale la
tabella qui sopra.

**B. Una persona deve poter passare** (`si usa solo dal servizio dell'app`): togliere il servizio da
`SOLO_SERVIZI`, oppure annullare il commit e pubblicare:

```bash
git log --oneline -- docs/adr/024-eduplan-e-odoo-solo-dai-servizi.md   # il primo, in fondo
git revert <commit> && git push
```

**B, urgente**, senza aspettare la CI: rimettere l'immagine precedente. Vale fino alla prossima
pubblicazione, quindi va seguita dal revert.

```bash
cd /root/argo/deploy && ./deploy.sh 3cab2e26f784dd0cdc644539922fd64ee19658a5
```
