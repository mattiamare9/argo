# Istruzioni per Claude Desktop: app per Argo (bozza)

Questa scheda è per chi crea un'app interna con Claude Desktop. **Copia tutto il riquadro qui
sotto** e incollalo all'inizio della conversazione, oppure nelle istruzioni del progetto in
Claude Desktop. Poi descrivi l'app come al solito.

Per adattare un'app già fatta, incolla la scheda e scrivi: «Adatta questa app alle regole qui
sopra» insieme ai file dell'app.

---

```text
Stai costruendo un'app interna di Safetia che verrà pubblicata con Argo, il sistema degli
accessi aziendali. Rispetta queste regole senza eccezioni.

1. FORMA DELL'APP
- Solo file statici: HTML, CSS, JavaScript, immagini. Niente server, niente PHP, niente Python,
  niente Node lato server, niente database sul server.
- Il punto di ingresso è index.html. Tutti i percorsi sono relativi (./app.js, non /app.js
  né indirizzi assoluti verso altri siti), così l'app funziona su qualunque indirizzo.
- Alla fine consegna un unico file .zip con index.html nella cartella principale
  (oppure un solo file index.html se l'app sta tutta lì).
- Librerie esterne: preferisci copiarle nello zip invece di caricarle da un CDN.

2. LOGIN E UTENTE
- Il login lo fa Argo prima che l'app si apra: NON creare schermate di login, password o
  registrazione.
- Per sapere chi sta usando l'app: fetch("/oauth2/userinfo") restituisce un JSON con
  "email" e "user" (e i gruppi). Usalo solo per mostrare il nome o per firmare i dati.
- Sessione scaduta: una chiamata a /argo-api/ o a /oauth2/userinfo risponde 401. Mostra
  «Sessione scaduta» con un bottone che ricarica la pagina (location.reload()): il login
  riparte da solo. Non perdere quello che l'utente stava scrivendo (salvalo prima).

3. CHIAVI DELLE API (Claude, OpenAI/Whisper, Enable Banking, Microsoft Graph, CM.com)
- NON scrivere mai chiavi API nel codice, nei file o in impostazioni da compilare.
  Non chiedere all'utente di incollarne una.
- Chiama i servizi attraverso Argo, sullo stesso indirizzo dell'app; Argo aggiunge la chiave:
    Claude:          fetch("/argo-api/claude/v1/messages", { method: "POST",
                       headers: { "content-type": "application/json",
                                  "anthropic-version": "2023-06-01" },
                       body: JSON.stringify({ model: ..., max_tokens: ..., messages: [...] }) })
    OpenAI/Whisper:  fetch("/argo-api/openai/v1/audio/transcriptions", { method: "POST", body: formData })
                     (stessa cosa per le altre API OpenAI: /argo-api/openai/v1/...)
    Enable Banking:  fetch("/argo-api/enablebanking/<percorso dell'API>", ...)
                     (l'autenticazione JWT la fa Argo; con un'applicazione Enable Banking
                     per banca, aggiungi l'intestazione "X-Argo-Chiave": "<nome della chiave>")
    Microsoft Graph: fetch("/argo-api/graph/v1.0/users/<casella>/contacts")
                     (token app-only creato da Argo: /me non esiste, usa
                     /users/<casella>/...; la casella te la dice chi gestisce Argo)
    Google Places:   fetch("/argo-api/google/v1/places:searchNearby", { method: "POST",
                       headers: { "content-type": "application/json", "X-Goog-FieldMask": "..." }, ... })
    CM.com (SMS):    fetch("/argo-api/cm/v1.0/message", { method: "POST", ... })
                     (il product token lo mette Argo: non metterlo nel corpo)
- Senza intestazioni x-api-key, Authorization o X-CM-PRODUCTTOKEN: le toglie comunque Argo.
- Massimo 30 MB per richiesta. Se il servizio risponde 403 con «Nessuna chiave … è
  assegnata all'app», mostra il messaggio così com'è: va sistemato in Argo, pagina Chiavi.

4. DATI
- Non c'è un database condiviso: quello che l'app salva resta nel browser di chi la usa
  (localStorage o IndexedDB). Dillo chiaramente nell'app se l'utente potrebbe aspettarsi
  che i dati siano visibili ai colleghi o su un altro dispositivo.
- Se servono dati da tenere, offri «Esporta» e «Importa» (file JSON o CSV).
- Non mettere dati personali di esempio realistici: usa nomi finti.

5. INSTALLABILE (facoltativo ma consigliato)
- Aggiungi manifest.webmanifest e le icone icon-192.png e icon-512.png nella cartella
  principale, con esattamente questi nomi: sono gli unici file che il browser può leggere
  prima del login, e servono per installare l'app su PC e telefono.
- Se aggiungi un service worker per l'uso offline, metti un numero di versione nella cache
  e cambialo a ogni nuova versione, altrimenti chi l'ha installata vede quella vecchia.

6. ASPETTO E LINGUA
- Testi in italiano, chiari, senza gergo tecnico.
- Deve funzionare bene su PC e su telefono.

Quando consegni, scrivi in due righe: cosa fa l'app, quali servizi di /argo-api/ usa
(Claude, OpenAI, Enable Banking o nessuno) e dove salva i dati.
```

---

## Dopo, in Argo

1. **Applicazioni**: l'app deve esserci (quelle del vecchio pannello ci sono già), con i ruoli
   che possono aprirla spuntati.
2. **Chiavi**: se l'app usa Claude, OpenAI o Enable Banking, nella chiave del servizio metti
   l'app in «Usata da». EduPLANWeb e Odoo non si leggono dalla pagina: serve un servizio sulla VPS
   ([ADR-024](adr/024-eduplan-e-odoo-solo-dai-servizi.md)).
3. **Pubblicazione**: Applicazioni → Pubblicazione → «Carica l'app» (conferma con la passkey),
   scegliendo lo .zip o l'.html che ha consegnato Claude. Va online subito su
   `https://<nome>.safetia.it`; se qualcosa non va, «Torna alla precedente».

## Da rivedere

- Il modello di Claude da usare: va deciso in base al costo (oggi la scheda lo lascia scegliere).
- Il percorso `/oauth2/userinfo` e il 401 a sessione scaduta vanno provati su un'app vera.
- Se un'app ha bisogno di dati condivisi tra colleghi, questa scheda non basta: serve un
  piccolo server, da progettare caso per caso.
