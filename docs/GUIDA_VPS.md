# Guida VPS: dal primo accesso ad Argo online

Passi in ordine, da eseguire una volta sola. Le righe nei riquadri sono comandi da copiare.
`DEPLOYMENT.md` resta il riferimento tecnico; qui c'è solo il percorso pratico.

VPS: Aruba, IP `195.231.64.149`, 8 vCPU, 16 GB RAM, 160 GB.

---

## Come funziona il server (da leggere prima)

Sulla VPS gireranno circa dieci app. Ognuna ha un suo **indirizzo** (sottodominio), ma
tutti gli indirizzi portano allo stesso IP:

```
argo.azienda.it        ┐
accesso.azienda.it     ├──►  195.231.64.149
gestionale.azienda.it  ┘
```

Il browser, quando si collega, dice quale indirizzo ha digitato. All'ingresso del server
c'è un solo programma, il **proxy** (Caddy, cartella `deploy/proxy/`), che fa due cose:

1. **legge l'indirizzo e passa la richiesta all'app giusta**, come un centralino che
   smista le telefonate;
2. **fa i certificati HTTPS** (il lucchetto nel browser) per tutti gli indirizzi, da solo
   e gratis (Let's Encrypt).

Le app non sono raggiungibili direttamente da Internet: si parla solo con il proxy, e il
proxy parla con le app attraverso una "rete interna" di Docker chiamata `proxy`.

```
Internet ──► proxy (porte 80/443, HTTPS) ──rete "proxy"──┬──► Argo
                                                          ├──► gestionale
                                                          └──► ...
```

Per questo ogni app ha il suo sottodominio e non un percorso tipo `195.231.64.149/argo`:
così le app restano separate e una non può leggere i dati di accesso di un'altra.

---

## Parte 1 – Entrare nella VPS

### 1.1 Nel pannello Aruba

- **Firewall**: apri in entrata le porte **22** (SSH), **80** e **443** (siti web).
  Oggi la 22 risulta chiusa: è il motivo per cui SSH non funziona.
- **Credenziali**: annota la password di `root` (dall'email di attivazione o dal pannello).
- **Sistema operativo**: deve essere **Ubuntu Server 24.04 LTS**. Se è un altro, reinstalla
  dal pannello con Ubuntu 24.04 (la VPS è vuota, non si perde niente).

### 1.2 Dal tuo PC: prima connessione

```bash
ssh root@195.231.64.149
```

Alla domanda "Are you sure you want to continue connecting?" rispondi `yes`, poi la password.
Se va in timeout: firewall del pannello ancora chiuso (punto 1.1).

### 1.3 Accesso con chiave invece che con password

Sul **tuo PC** (non sulla VPS), se non hai già una chiave in `~/.ssh/id_ed25519`:

```bash
ssh-keygen -t ed25519            # Invio a tutte le domande va bene
ssh-copy-id root@195.231.64.149  # copia la chiave sulla VPS
ssh root@195.231.64.149          # ora entra senza password
```

### 1.4 Solo chiave, niente password

Si lavora come `root` (un utente separato nel gruppo `docker` avrebbe comunque gli stessi
poteri). Quello che conta è che root non sia raggiungibile con una password. Dopo aver
verificato che `ssh root@195.231.64.149` entra **senza** chiedere la password:

```bash
echo 'PasswordAuthentication no' > /etc/ssh/sshd_config.d/no-password.conf
systemctl restart ssh
```

---

## Parte 2 – Preparare il server

Tutto come `root`.

```bash
apt update && apt upgrade -y
apt install -y docker.io docker-compose-v2 git
docker run --rm hello-world      # deve stampare "Hello from Docker!"
```

Firewall: basta quello del pannello Aruba, con aperte solo 22, 80 e 443 (`ufw` non serve, e
per le porte pubblicate da Docker verrebbe comunque scavalcato).

---

## Parte 3 – Collegare GitHub

Il repository è **pubblico**: per scaricarlo non serve nessuna chiave.

```bash
cd ~
git clone https://github.com/mattiamare9/argo.git
```

Il codice è ora in `/root/argo`. Il percorso conta: il deploy automatico (Parte 7)
entra proprio lì.

Le immagini delle app (già compilate da GitHub) si scaricano più avanti, da sole: anche
quelle sono pubbliche.

---

## Parte 4 – Prima di accendere Argo: cosa serve dal titolare

> **Non avviare Argo con valori provvisori.** Al primo avvio Keycloak (il login) salva
> dentro di sé indirizzi ed email; cambiarli dopo si può, ma solo a mano dalla sua console.

Servono:

1. **I due indirizzi** (es. `argo.azienda.it` e `accesso.azienda.it`) e qualcuno che crei
   nel DNS del dominio due record **A** verso `195.231.64.149`. Si controlla così (dal tuo PC):

   ```bash
   dig +short argo.azienda.it      # deve rispondere 195.231.64.149
   dig +short accesso.azienda.it
   ```

2. **Un modo per spedire email** (il primo amministratore riceve per email il link per
   creare la passkey). Microsoft 365 richiede l'amministratore (domanda 3 al titolare).
   In attesa va bene qualunque servizio SMTP con utente e password (anche la posta Aruba).

Le Parti 1–3 si possono fare subito; dalla Parte 5 servono queste due cose.

---

## Parte 5 – Accendere il proxy

```bash
cd ~/argo/deploy/proxy
cp .env.example .env
nano .env        # metti la tua email (avvisi di Let's Encrypt) e i due indirizzi di Argo
docker compose up -d
docker compose logs -f   # Ctrl+C per uscire
```

Finché Argo non è acceso i log mostrano errori di connessione verso `argo`: è normale.

---

## Parte 6 – Accendere Argo

### 6.1 Il file con i segreti

```bash
cd ~/argo/deploy
cp .env.prod.example .env.prod
chmod 600 .env.prod
```

Genera le password (ognuna diversa). Questo comando ne stampa una a ogni esecuzione:

```bash
python3 -c "import secrets;print(secrets.token_urlsafe(32))"
```

E questo la chiave per `ARGO_SECRETS_KEY`:

```bash
python3 -c "import os,base64;print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

Apri `nano .env.prod` e compila:

| Voce | Cosa metterci |
|---|---|
| `ARGO_DOMAIN`, `ARGO_AUTH_DOMAIN` | i due indirizzi (gli stessi di `proxy/.env`) |
| `POSTGRES_PASSWORD`, `ARGO_APP_DB_PASSWORD`, `KEYCLOAK_DB_PASSWORD`, `KC_ADMIN_PASSWORD`, `ARGO_BACKEND_CLIENT_SECRET`, `ARGO_DASHBOARD_CLIENT_SECRET` | una password generata ciascuna |
| `ARGO_SECRETS_KEY` | la chiave generata col secondo comando |
| `ARGO_SMTP_*` | i dati del servizio email |
| `ARGO_BACKUP_PASSPHRASE` | una password generata: **salvala anche fuori dalla VPS** (es. password manager), senza non si leggono i backup |

Salva una copia di `.env.prod` nel tuo password manager: se la VPS si rompe, serve quella.

### 6.2 Avvio

```bash
cd ~/argo/deploy
./deploy.sh main
```

Scarica le immagini, avvia tutto e aspetta che l'API risponda (fino a 5 minuti la prima
volta: Keycloak è lento a partire). Alla fine scrive `Deploy di main completato`.

Verifica:

```bash
docker compose -f compose.prod.yaml --env-file .env.prod ps   # tutti "running"/"healthy"
curl https://argo.azienda.it/api/health                         # "status":"ok"
```

Nel browser `https://argo.azienda.it` deve mostrare la pagina di accesso con il lucchetto.

### 6.3 Il primo amministratore

```bash
docker compose -f compose.prod.yaml --env-file .env.prod exec api \
  python -m app.cli bootstrap-admin --employee-id ADMIN --email tua@email.it \
  --first-name Nome --last-name Cognome
```

Arriva un'email "Attiva il tuo accesso ad Argo": dal link si crea la passkey.

### 6.4 Lettura dei dipendenti da EduPLANWeb

Il Sync Agent gira sulla VPS come container di Argo e legge gli utenti da EduPLANWeb ogni
15 minuti. Crea la sua chiave (compare **una volta sola**):

```bash
docker compose -f compose.prod.yaml --env-file .env.prod exec api \
  python -m app.cli create-agent --name eduplan
```

Aggiungi in fondo a `.env.prod` (con `nano .env.prod`):

```
COMPOSE_PROFILES=eduplan
ARGO_AGENT_API_KEY=<la chiave appena creata>
EDUPLAN_USERNAME=<utente di sola lettura di EduPLANWeb>
EDUPLAN_PASSWORD=<la sua password>
```

Poi `./deploy.sh main` e controlla:

```bash
docker compose -f compose.prod.yaml --env-file .env.prod logs sync-agent --tail 30
```

Deve comparire `Snapshot inviato: N dipendenti`. Le righe `escluso` sono gli account che
Argo non può usare (senza cognome, email ripetuta…): sono da sistemare in EduPLANWeb.

La lettura **non dà accessi a nessuno**: i dipendenti compaiono in Dipendenti → "Da invitare"
e l'account con l'email per la passkey parte solo quando li selezioni e premi "Invita".

### 6.5 Ruoli e app interne

Ogni persona ha un **ruolo** (Admin, Amministrazione, Uff. Adempimenti, Esterni…) e ogni app
interna ha i **ruoli ammessi**: è la matrice del vecchio pannello app, ora in Argo
(Applicazioni → "App interne e ruoli"). Admin apre tutte le app. Si invita solo chi ha un
ruolo; "Nessun ruolo" toglie la persona da quelle da invitare (tendina in fondo alla lista).

Per Argo ogni app interna è un gruppo Keycloak `app-<identificativo>`: il worker ci mette e
toglie le persone entro un minuto da ogni cambio di ruolo o di matrice. Le app sulla VPS
lasciano entrare solo i membri del loro gruppo.

**Importare la matrice e i ruoli del vecchio pannello** (dopo la sezione 6.4, così le persone
esistono già in Argo). Il file `argo-accessi-import.json` contiene le email: copialo dal PC
alla VPS, importalo e poi cancellalo.

```bash
# dal PC
scp argo-accessi-import.json root@195.231.64.149:/root/argo/deploy/
# sulla VPS, in /root/argo/deploy (il file passa dallo standard input: nel container non resta nulla)
docker compose -f compose.prod.yaml --env-file .env.prod exec -T api \
  python -m app.cli import-access /dev/stdin < argo-accessi-import.json
rm argo-accessi-import.json
```

Si può ripetere: le app già presenti aggiornano solo i ruoli. Le righe `non trovata in Argo`
sono persone non ancora lette da EduPLANWeb (account anomali): rilancialo dopo le correzioni.

**Un altro amministratore della dashboard** (per esempio il titolare): prima invitalo da
Dipendenti, poi

```bash
docker compose -f compose.prod.yaml --env-file .env.prod exec api \
  python -m app.cli make-admin --employee-id edu-<Id>
```

**Chi ha già un account creato a mano** (l'amministratore iniziale) non va invitato: si collega.
Riceve sempre tutte le app interne; inviti, uscite e cambi nome in EduPLANWeb non lo toccano.

```bash
docker compose -f compose.prod.yaml --env-file .env.prod exec api \
  python -m app.cli link-account --employee-id edu-<Id> --account admin
```

---

## Parte 7 – Aggiornamenti automatici da GitHub

Dopo questa parte, ogni modifica pubblicata su `main` arriva da sola sulla VPS.
GitHub entra nella VPS con una chiave SSH sua, usata solo per questo.

Sul **tuo PC**:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/argo_deploy -N "" -C "github-deploy"
ssh-copy-id -i ~/.ssh/argo_deploy.pub root@195.231.64.149
ssh-keyscan 195.231.64.149       # copia tutto l'output
```

Su GitHub: repository → **Settings → Secrets and variables → Actions**:

| Tipo | Nome | Valore |
|---|---|---|
| Secret | `DEPLOY_HOST` | `195.231.64.149` |
| Secret | `DEPLOY_USER` | `root` |
| Secret | `DEPLOY_SSH_KEY` | il contenuto di `~/.ssh/argo_deploy` (il file **senza** `.pub`) |
| Secret | `DEPLOY_KNOWN_HOSTS` | l'output di `ssh-keyscan` |
| Variable | `DEPLOY_ENABLED` | `true` |

Poi cancella la chiave privata dal PC (`rm ~/.ssh/argo_deploy`): ora la conserva GitHub.
È una chiave di root: chi ha i permessi di amministratore sul repository GitHub può, di
fatto, entrare nel server. Tieni attiva la verifica in due passaggi sul tuo account GitHub.

---

## Parte 8 – Backup notturno

```bash
mkdir -p /var/backups/argo
crontab -e       # aggiungi la riga sotto
```

```
30 2 * * * cd /root/argo/deploy && ./backup.sh compose.prod.yaml .env.prod /var/backups/argo >> /var/backups/argo/backup.log 2>&1
```

Il backup comprende i database delle app e, di Riunioni, verbali e documenti. Audio e foto di Riunioni si
salvano una volta sola in `/var/backups/argo/riunioni-media` (voce in Opus, circa 11 MB l'ora; dei video resta
la sola voce). Per riaverli in una cartella nuova: `./restore-riunioni.sh .env.prod <backup> /var/backups/argo <cartella>`.
I backup vecchi non si cancellano da soli, e un file tolto da Riunioni resta in `riunioni-media`.

Ogni notte alle 2:30 un backup cifrato. Va anche copiato **fuori** dalla VPS (passo da
definire: uno storage esterno).

Monitoraggio: su un servizio gratuito di uptime (es. UptimeRobot) aggiungi
`https://accessi.safetia.it/api/health`, controllo ogni 5 minuti, avviso via email.

---

## Aggiungere un'altra app

Esempio: un'app "gestionale" che dentro il suo container risponde sulla porta 8080, da
pubblicare su `gestionale.azienda.it`.

**1. DNS.** Record A `gestionale.azienda.it` → `195.231.64.149` (come per Argo).

**2. L'app si collega alla rete `proxy` e non apre porte.** Nel `compose.yaml` dell'app:

```yaml
services:
  gestionale:
    image: ...
    # niente "ports:" — ci pensa il proxy
    networks: [proxy]

networks:
  proxy:
    external: true   # la rete esiste già, l'ha creata il proxy
```

Se l'app ha anche un database, il database **non** va sulla rete `proxy`, solo l'app web.
Il nome del servizio (`gestionale`) deve essere unico tra tutte le app sulla rete.

**3. Dici al proxy dove mandare le richieste.** Crea il file
`~/argo/deploy/proxy/sites/gestionale.caddy` con:

```
gestionale.azienda.it {
	reverse_proxy gestionale:8080
}
```

Si legge: "chi chiede `gestionale.azienda.it`, passalo al servizio `gestionale`, porta 8080".

**4. Riavvia il proxy.**

```bash
cd ~/argo/deploy/proxy && docker compose restart caddy
```

Entro un minuto `https://gestionale.azienda.it` funziona, con il certificato già fatto.

I file in `sites/` restano solo sulla VPS (non vanno su GitHub): ogni server ha le sue app.

### App interna con il login Argo (solo chi ha il ruolo)

Davanti alle app fatte in casa c'è un **portinaio** (oauth2-proxy, container `apps-login` del
proxy): chi apre l'app passa dal login Argo con la passkey ed entra solo se il suo ruolo è
spuntato per quell'app in Applicazioni. L'app non va modificata: riceve chi è nell'header
`X-Auth-Request-Email`. Chi esce o perde il ruolo resta fuori entro 5 minuti.

**Una volta sola: accendere il portinaio.** (Sulla VPS di Safetia è già acceso dal 1° dicembre 2026.)

```bash
cd ~/argo/deploy
./keycloak/apps-client.sh compose.prod.yaml .env.prod   # crea argo-apps e argo-desktop, stampa APPS_CLIENT_SECRET=...
openssl rand -base64 32 | tr -- '+/' '-_'                # il valore per APPS_COOKIE_SECRET
nano proxy/.env                                          # aggiungi le 4 righe sotto
```

```
COMPOSE_PROFILES=apps
APPS_PARENT_DOMAIN=safetia.it
APPS_CLIENT_SECRET=<il valore stampato dallo script>
APPS_COOKIE_SECRET=<il valore di openssl>
```

```bash
cd proxy && docker compose up -d && docker compose logs apps-login --tail 5
```

Nel log deve comparire `OAuthProxy configured for Keycloak OIDC Client ID: argo-apps`.

**Per ogni app interna** (esempio: le piantine su `segnaletica.safetia.it`):

1. In Argo, Applicazioni → "Aggiungi" → **App interna**, identificativo `segnaletica` (le app del
   vecchio pannello ci sono già dall'import della 6.5); poi spunta i ruoli ammessi nella tabella. Argo crea il gruppo `app-segnaletica` e ci mette le persone.
2. DNS: record A `segnaletica.safetia.it` → `195.231.64.149`.
3. I file dell'app (se è statica, come pev-app: il contenuto di `dist/`) in
   `/srv/apps/segnaletica/` sulla VPS (fuori dal repository di Argo; meglio se la pubblica il CI
   dell'app, come pev-app). Se invece è un container, come nella sezione sopra.
4. `~/argo/deploy/proxy/sites/segnaletica.caddy`:

```
segnaletica.safetia.it {
	import argo_login segnaletica
	root * /srv/segnaletica
	file_server
}
```

   (per un container, al posto di `root`/`file_server`: `reverse_proxy <servizio>:<porta>`)

5. `cd ~/argo/deploy/proxy && docker compose restart caddy`

L'identificativo dopo `app-` deve essere lo stesso di Argo: è il nome del gruppo.

### App interne caricate da Argo (senza toccare la VPS)

Il modo normale per le app statiche (HTML e JavaScript, come quelle fatte con Claude Desktop
seguendo [ISTRUZIONI_APP_CLAUDE.md](ISTRUZIONI_APP_CLAUDE.md)): **Applicazioni →
Pubblicazione → Carica l'app**, con conferma passkey. Lo fanno titolare e amministratore.
Serve solo che l'app esista come «App interna» e che il suo sottodominio punti alla VPS.
Niente file in `sites/` e niente riavvii: il proxy ha una regola unica per `<slug>.safetia.it`
e chiede ad Argo il permesso prima di creare il certificato. Le app con un `sites/<slug>.caddy`
(segnaletica, che arriva dal CI di pev-app) restano come sono: Argo le mostra «Pubblicate da
GitHub» e non le tocca.

Come stanno i file: `/srv/apps/<slug>` è un link alla versione online in
`/srv/apps/.releases/<slug>/`, dove resta anche la precedente (bottone «Torna alla
precedente»). Dettagli e scelte: [PIANO_CARICA_APP.md](PIANO_CARICA_APP.md).

**Una volta sola** (sulla VPS di Safetia fatto il 3 dicembre 2026):

```bash
chown 10001:10001 /srv/apps                       # l'API di Argo (utente 10001) ci scrive
echo "ARGO_APPS_PARENT_DOMAIN=safetia.it" >> ~/argo/deploy/.env.prod
# dopo il deploy di Argo con questa versione:
cd ~/argo/deploy/proxy && docker compose up -d --force-recreate caddy
```

### Sopralluogo (sopralluogo.safetia.it)

PWA nel repository `mattiamare9/sopralluoghi`: a ogni push su `main` la sua GitHub Action
sincronizza `app/` in `/srv/apps/sopralluogo` con una chiave che può solo quello (`rrsync` in
`/root/.ssh/authorized_keys`, segreti `SOPRALLUOGO_SSH_KEY` e `VPS_KNOWN_HOSTS`). In Argo risulta
«Pubblicata da GitHub». Chiavi in Argo con "Usata da: sopralluogo": Claude, OpenAI, Google Places.

### Riunioni (riunioni.safetia.it)

App di Giorgio per i verbali (repository `mattiamare9/riunioni`: ramo `giorgio` = revisioni come arrivano
da Drive senza chiavi, `main` = adattata a Linux). Container `riunioni` in `/root/riunioni`, nessuna porta
pubblicata, sito in `proxy/sites/riunioni.caddy`. Si aggiorna dal PC con `deploy/pubblica.sh` (nessuna CI):
interrompe le trascrizioni in corso. Dati nel volume `riunioni-data`: riunioni, risultati, cestino.
Claude ed EduPLANWeb passano dal ponte con il client `svc-riunioni`; le chiavi si assegnano in Argo
con "Usata da: riunioni".
La posta parte con il token della persona (chiave «Outlook automazione»): il ponte lascia a Riunioni solo
`sendMail` dalla casella di chi è collegato (`GRAPH_SOLO_PROPRIA` in `relay.py`), mai automazione@.
La lettura gratuita della penna serve anche Sopralluogo: `proxy/sites/sopralluogo.caddy` manda lì
`/api/penna-grafia`, e l'app Android passa da `/api/relay/sopralluogo/grafia` (API → Caddy di Argo, porta interna
8081 → Riunioni); se Riunioni è ferma, Sopralluogo perde solo quel pulsante.

### CatturaPagine (catturapagine.safetia.it)

Programma Windows (`.exe`) del repository `mattiamare9/cattura-schermate`: a ogni push su `main`
la sua CI crea la release `build-N` su GitHub (repository privato) e copia lo stesso exe con la
pagina `download/index.html` in `/srv/apps/catturapagine` (chiave `rrsync` limitata a quella
cartella, segreti `CATTURAPAGINE_SSH_KEY` e `VPS_KNOWN_HOSTS`). Si scarica solo dopo il login Argo
con un ruolo che apre CatturaPagine. In Argo risulta «Pubblicata da GitHub».

### Blocco appunti (appunti.safetia.it)

App Android nativa (Java) del repository `mattiamare9/blocco-appunti`: a ogni push su `main` la CI
compila e firma l'APK (keystore solo nei segreti `APPUNTI_KEYSTORE_*`, stesso certificato della 2.0)
e lo copia con la pagina di download in `/srv/apps/appunti` (chiave `rrsync`, segreti
`APPUNTI_SSH_KEY` e `VPS_KNOWN_HOSTS`). Nell'app si entra con la passkey (client `argo-mobile`,
ritorno `it.safetia.bloccoappunti:/argo`, gruppo `app-appunti`); l'AI passa dal ponte: audio per parlante
con OpenAI (`/api/relay/appunti/openai/…`), OCR e relazione con Claude (`…/claude/…`), chiavi della
pagina Chiavi con "Usata da" Appunti. Un'altra app
Android con il login Argo aggiunge il suo schema a `redirectUris` in `keycloak/apps-client.sh`.

### Chiavi delle API per le app (Claude, OpenAI/Whisper, Enable Banking, Microsoft Graph, CM.com)

Le app non contengono più le chiavi: chiamano Argo, che controlla chi è e aggiunge la chiave.

1. In Argo → Chiavi → "Aggiungi": scegli il **Servizio** e spunta in "Usata da" le app che lo
   usano. Per Enable Banking: ID applicazione e il contenuto del file `.pem`. Per Microsoft
   Graph: ID del tenant, ID applicazione e segreto client di un'app registrata in Entra ID con
   permessi di tipo **Applicazione** (es. `Contacts.Read`, `Mail.Send`) e consenso
   amministratore; Argo chiede da sé il token a Microsoft. Serve anche la **casella**: con i
   permessi "Applicazione" la chiave varrebbe per tutte le caselle dell'azienda, Argo lascia
   passare solo `/users/<casella>/…` (niente `/me`, `/users`, `$batch`). Il limite in Exchange
   (Application Access Policy) resta consigliato in più. Per CM.com: il product token.
   Ogni app usa una sola chiave per servizio.
2. Nell'app si cambia solo l'indirizzo del servizio, la chiave si toglie:
   - **webapp dietro il portinaio** (es. sopralluogo): `https://api.anthropic.com/v1/messages`
     diventa `/argo-api/claude/v1/messages` (stesso sito, niente chiave, niente CORS);
     `/argo-api/openai/...` per Whisper/GPT, `/argo-api/enablebanking/...` per la banca,
     `/argo-api/graph/v1.0/...` per Outlook, `/argo-api/cm/v1.0/message` per gli SMS;
   - **programma .exe**: `https://accessi.safetia.it/api/relay/<app>/claude/v1/messages` con
     l'intestazione `Authorization: Bearer <ArgoLogin.AccessToken("<App>")>`.
3. Passa solo chi è nel gruppo `app-<app>` (ruolo spuntato in Applicazioni) e solo se la chiave ha
   quell'app in "Usata da". Chi esce perde l'accesso entro 5 minuti; la chiave non si cambia.
   Ogni chiamata è nel log dell'API (`ponte <persona> <app> ...`).
   **EduPLANWeb e Odoo** rispondono solo ai servizi sulla VPS, mai al browser o a un .exe: perché e
   come tornare indietro in [ADR-024](adr/024-eduplan-e-odoo-solo-dai-servizi.md).

Dopo aver aggiornato il proxy (`git pull` è automatico): `cd ~/argo/deploy/proxy && docker compose up -d`.

### Portale delle app (app.safetia.it)

Pagina con le app che il ruolo di ciascuno apre: chi entra fa il login Argo e vede solo le sue.
La pagina è nel repository (`deploy/proxy/portal/`), il sito in `~/argo/deploy/proxy/sites/app.caddy`:

```
app.safetia.it {
	import argo_portal
}
```

Il collegamento di ogni app è il campo **URL** in Argo → Applicazioni; senza URL la scheda compare
ma non si apre ("Indirizzo non ancora impostato").

### Programma .exe con il login Argo

I programmi Windows fatti in casa (esempio: CatturaPagine) all'avvio aprono il browser sul login
Argo con la passkey e partono solo se la persona è nel gruppo `app-<identificativo>`. Usano il
client Keycloak `argo-desktop`, creato dallo stesso `apps-client.sh` della sezione sopra (basta
averlo lanciato una volta; il portinaio non serve). Poi controllano da soli ogni 24 ore; due
"no" di fila bloccano il programma, offline funziona fino a 7 giorni dall'ultimo controllo. Chi
viene disattivato in Argo deve rifare il login e non ci riesce: programma fermo al primo avvio.

Il codice è in `ArgoLogin.cs` + `ArgoLogin.Windows.cs` del repo CatturaPagine: per un altro
programma si copiano i due file e in `Main` si mette `if (!ArgoLogin.Ensure("NomeApp")) return;`.

**Prima di pubblicare l'exe col login**, le persone che lo usano devono avere già l'account Argo
(invitate, con la passkey) e il ruolo spuntato per l'app: altrimenti al primo avvio restano fuori.

---

## Comandi utili

```bash
cd ~/argo/deploy
docker compose -f compose.prod.yaml --env-file .env.prod ps          # stato di Argo
docker compose -f compose.prod.yaml --env-file .env.prod logs -f api # log dell'API
cd proxy && docker compose logs -f                                    # log del proxy
docker stats                                                          # RAM e CPU per container
```
