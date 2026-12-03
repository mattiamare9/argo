# Piano: «Carica l'app» in Argo (A)

Obiettivo: chi amministra Argo (anche senza esperienza tecnica) pubblica un'app interna
**statica** caricando un `.zip` o un `.html` da Argo. Nessun accesso alla VPS e nessun file da
scrivere a mano. Le regole per costruire l'app sono in [ISTRUZIONI_APP_CLAUDE.md](ISTRUZIONI_APP_CLAUDE.md) (B).

Fuori dal piano: app con un server o un database propri, che restano un lavoro tecnico (sezione
«Aggiungere un'altra app» di GUIDA_VPS.md), e la cronologia di tutte le versioni.

## Come la vede chi la usa

Applicazioni → apri un'app interna → riquadro **Pubblicazione**:

- stato: «Non ancora pubblicata» oppure «Pubblicata il 3 dic 2026 da Giorgio Baldo · 1,2 MB · Apri»;
- **Carica nuova versione**: trascini o scegli `.zip`/`.html`, Argo chiede la conferma con la
  passkey (come per vedere una chiave), controlla il file e lo mette online subito;
- **Torna alla versione precedente**: un clic, se esiste;
- errori in italiano: «Nello zip manca index.html», «Il file supera i 50 MB», ecc.

La pubblicazione finisce nel Registro: chi, quando, quale app, dimensione e impronta (sha256) del file.

## Pezzi da costruire

### 1. Proxy: un'unica regola per tutte le app (niente più file in `sites/`)

Nel Caddyfile, un blocco «tutto il resto»:

```
https:// {
	tls { on_demand }
	import argo_login {labels.2}      # app-<primo pezzo del dominio>
	root * /srv/{labels.2}
	file_server
}
```

- **Certificati:** Caddy li chiede a Let's Encrypt al primo accesso (`on_demand`). Per non
  farli chiedere a chiunque punti un dominio sulla VPS, l'opzione globale
  `on_demand_tls { ask http://argo/api/portal/tls-ok }` chiede ad Argo, e Argo risponde 200 solo
  per `<slug>.<APPS_PARENT_DOMAIN>` di un'app interna attiva.
- I siti scritti a mano (accessi, login, app, segnaletica) hanno la precedenza: restano come sono.
- Va verificato che `{labels.2}` funzioni dentro `forward_auth uri`. Se non funziona, la
  regola usa `map` per ricavare lo slug, oppure Argo genera i blocchi.
- App non pubblicata: una pagina «Questa app non è ancora stata pubblicata» invece di un 404 vuoto.
- **Insieme:** per le chiamate fetch (`Sec-Fetch-Mode` diverso da `navigate`) rispondere
  **401** invece del rimando al login. Così le app capiscono subito che la sessione è scaduta e
  la regola 2 di B si semplifica.

### 2. Backend: `POST /api/applications/{slug}/site`

- Solo `iam-admin`, CSRF e conferma recente con passkey (`require_confirmation`, come per le chiavi).
- Solo app con connettore `sso`, cioè le app interne.
- **Controlli sul file** (il punto delicato: lo zip arriva da fuori):
  - al massimo 50 MB caricati, 200 MB una volta estratti e 2000 file;
  - nessun percorso assoluto, nessun `..`, nessun link simbolico (zip-slip);
  - un `.html` singolo diventa `index.html`; se lo zip ha una sola cartella principale, si
    toglie quel livello; senza `index.html` lo zip è rifiutato;
  - nessun file eseguibile lato server da servire: comunque Caddy serve solo file statici.
- **Scrittura sicura:** estrazione in `/srv/apps/.tmp-<slug>-<uuid>`, poi scambio atomico:
  `<slug>` diventa `.prev-<slug>` e la nuova cartella prende il suo posto. Chi sta usando l'app
  non vede mai una versione a metà.
- `POST /api/applications/{slug}/site/rollback` scambia `<slug>` con `.prev-<slug>`.
- `GET /api/applications/{slug}/site`: stato (data, autore, dimensione, sha256, se esiste una
  versione precedente), salvato in una tabella `app_sites` (migrazione nuova).
- Audit: `app.site.published` e `app.site.rolled_back`.

### 3. Docker

- Il container `api` monta `/srv/apps` della VPS in scrittura. Il proxy continua a vederla in
  sola lettura. Gli utenti della cartella vanno allineati: oggi è dell'utente del deploy di
  pev-app.
- **Da decidere:** segnaletica continua a pubblicarsi dal suo CI e Argo non tocca le cartelle
  che non ha creato lui, oppure Argo le gestisce tutte e anche il CI di pev-app passa da Argo.

### 4. Frontend

- Riquadro Pubblicazione nella scheda dell'app (Applicazioni), con caricamento trascinando
  il file, barra di avanzamento, stato ed errori.
- Il link «Apri» punta a `config.url`. Alla prima pubblicazione Argo lo imposta da solo a
  `https://<slug>.<APPS_PARENT_DOMAIN>`.

### 5. Prove

- Test backend: zip valido, zip-slip (`../`, percorso assoluto, link simbolico), troppo
  grande, senza `index.html`, html singolo, cartella principale da togliere, ruolo
  `iam-owner` rifiutato, conferma passkey mancante, rollback.
- Prova vera: un'app fatta da Claude Desktop con la scheda B, caricata in sviluppo e aperta
  da un utente con il ruolo e da uno senza.

## Ordine di lavoro

1. Backend: caricamento, controlli e scambio atomico, con i test.
2. Frontend: riquadro Pubblicazione.
3. Proxy: regola unica, `on_demand_tls` con `ask`, 401 per fetch; provati in sviluppo con
   domini finti.
4. VPS: mount, permessi, nuova regola; si toglie `sites/segnaletica.caddy` solo dopo aver
   verificato la regola unica.
5. GUIDA_VPS.md e scheda B aggiornate; prova con Giorgio su un'app vera.

## Domande aperte

- Limite di 50 MB: basta per le app di Giorgio?
- Bastano una versione precedente, o serve una cronologia?
- Pubblicare deve poterlo fare anche il titolare (`iam-owner`), o solo l'amministratore?
- sopralluogo, appunti e movimentibanca sono statiche? Senza il loro codice non si sa se
  rientrano in questo piano.
- Rischio da accettare: un'app caricata gira con il login di chi la apre e può usare le chiavi
  assegnate a quell'app. Per questo pubblica solo chi amministra, con conferma passkey e
  traccia nel Registro.
