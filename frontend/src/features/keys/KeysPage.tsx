import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  CircleHelpIcon,
  CopyIcon,
  EyeIcon,
  EyeOffIcon,
  LockKeyholeIcon,
  PencilIcon,
  PlusIcon,
} from "lucide-react"
import { useState, type FormEvent } from "react"

import { Button, buttonVariants } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
} from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { useMe } from "@/features/auth/api"
import { apiGet, apiPost, ApiError } from "@/lib/api"

type ApiKey = {
  id: string
  name: string
  description: string
  hint: string
  used_by: string[]
  provider: Provider | null
  client_id: string | null
  tenant_id: string | null
  mailbox: string | null
  updated_at: string
  updated_by: string
}

type App = { slug: string; name: string; connector: string }

// Servizi che le app chiamano tramite Argo (/argo-api/<servizio>/…): la chiave resta qui.
type Provider =
  | "claude"
  | "openai"
  | "enablebanking"
  | "graph"
  | "cm"
  | "google"
  | "gemini"
  | "centropaghe"
  | "odoo"
  | "odooweb"
  | "eplan"
  | "brevo"
  | "dropbox"
  | "unicredit"
  | "stripe"
  | "paypal"
const PROVIDERS: Record<Provider, string> = {
  claude: "Claude (Anthropic)",
  openai: "OpenAI (Whisper, GPT)",
  enablebanking: "Enable Banking",
  graph: "Microsoft Graph (Outlook: contatti, email)",
  cm: "CM.com (SMS)",
  google: "Google Maps (Places)",
  gemini: "Google Gemini (AI Studio)",
  centropaghe: "Centro Paghe (RilevaFullWeb, presenze)",
  odoo: "Odoo (solo lettura)",
  odooweb: "Odoo: stampa dei PDF (login web)",
  eplan: "Eduplanweb (solo lettura)",
  brevo: "Brevo (email marketing e transazionali)",
  dropbox: "Dropbox (caricare file in una cartella)",
  unicredit: "UniCredit PagOnline (POS virtuale)",
  stripe: "Stripe (pagamenti online)",
  paypal: "PayPal (pagamenti online)",
}
const PROVIDER_ITEMS = [
  { value: "", label: "Nessuno: solo da conservare" },
  ...Object.entries(PROVIDERS).map(([value, label]) => ({ value, label })),
]
const TEXTAREA =
  "min-h-28 w-full rounded-lg border border-input bg-transparent px-2.5 py-2 font-mono text-xs outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 dark:bg-input/30"

const time = new Intl.DateTimeFormat("it-IT", { timeStyle: "short" })
const date = new Intl.DateTimeFormat("it-IT", { dateStyle: "medium" })
const CONFIRM_URL = "/api/auth/login?next=/chiavi&confirm=1"

async function send(method: "PATCH" | "DELETE", path: string, body?: unknown) {
  const response = await fetch(path, {
    method,
    headers: { "X-Argo-CSRF": "1", "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    throw new ApiError(
      response.status,
      data?.detail ?? `Errore ${response.status}`
    )
  }
}

function useKeys() {
  return useQuery({
    queryKey: ["keys"],
    queryFn: () => apiGet<ApiKey[]>("/api/keys"),
  })
}

function useApps() {
  return useQuery({
    queryKey: ["applications"],
    queryFn: () => apiGet<App[]>("/api/applications"),
  })
}

export function KeysPage() {
  const keys = useKeys()
  const apps = useApps()
  const me = useMe()
  const until = me.data?.confirmed_until
    ? new Date(me.data.confirmed_until)
    : null
  const appName = (slug: string) =>
    apps.data?.find((a) => a.slug === slug)?.name ?? slug

  return (
    <div className="flex flex-col gap-8 px-4 py-8 md:px-12 md:py-14">
      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h1 className="text-4xl font-bold tracking-[-0.03em]">Chiavi</h1>
          <NewKeyDialog
            apps={(apps.data ?? []).filter((a) => a.connector === "sso")}
          />
        </div>
        <div className="flex items-center gap-1 text-muted-foreground">
          <p>Le chiavi delle API usate dalle app interne.</p>
          <Popover>
            <PopoverTrigger
              openOnHover
              delay={100}
              render={
                <Button
                  variant="ghost"
                  size="icon-xs"
                  aria-label="Dove stanno le chiavi"
                  className="text-muted-foreground"
                />
              }
            >
              <CircleHelpIcon aria-hidden />
            </PopoverTrigger>
            <PopoverContent
              align="start"
              className="w-[min(22rem,calc(100vw-2rem))] p-3 text-sm leading-relaxed"
            >
              Stanno cifrate qui, non su Dropbox: chi lascia l&apos;azienda non
              se le porta via. Ogni volta che una chiave viene mostrata, il
              Registro lo annota.
            </PopoverContent>
          </Popover>
        </div>
      </div>

      <div
        aria-live="polite"
        className="flex flex-col gap-3 rounded-lg border bg-card p-4 sm:flex-row sm:items-center sm:justify-between"
      >
        <span className="flex items-center gap-2 text-sm">
          <LockKeyholeIcon
            aria-hidden
            className="size-4 text-muted-foreground"
          />
          {until
            ? `Valori visibili fino alle ${time.format(until)}: puoi mostrarne quanti ne servono.`
            : "Per vedere i valori conferma con la passkey: vale 10 minuti per tutte le chiavi."}
        </span>
        {!until && (
          <a href={CONFIRM_URL} className={buttonVariants({ size: "sm" })}>
            Conferma con passkey
          </a>
        )}
      </div>

      {keys.isPending ? (
        <Skeleton className="h-40 w-full" />
      ) : keys.isError ? (
        <p role="alert" className="text-destructive">
          {keys.error.message}
        </p>
      ) : keys.data.length === 0 ? (
        <p className="text-muted-foreground">
          Nessuna chiave salvata: aggiungi la prima con «Aggiungi una chiave».
        </p>
      ) : (
        // prima le chiavi usate dalle app, sotto quelle solo da conservare
        [
          keys.data.filter((k) => k.provider),
          keys.data.filter((k) => !k.provider),
        ].map(
          (group, i) =>
            group.length > 0 && (
              <div key={i} className="flex flex-col gap-3">
                {i === 1 && (
                  <div className="flex items-center gap-3 text-xs text-muted-foreground">
                    <span aria-hidden className="h-px flex-1 bg-border" />
                    Solo da conservare
                    <span aria-hidden className="h-px flex-1 bg-border" />
                  </div>
                )}
                <ul className="flex flex-col divide-y rounded-lg border bg-card">
                  {group.map((key) => (
                    <KeyRow
                      key={key.id}
                      apiKey={key}
                      unlocked={until !== null}
                      appName={appName}
                    />
                  ))}
                </ul>
              </div>
            )
        )
      )}
    </div>
  )
}

function KeyRow({
  apiKey,
  unlocked,
  appName,
}: {
  apiKey: ApiKey
  unlocked: boolean
  appName: (slug: string) => string
}) {
  const client = useQueryClient()
  const [value, setValue] = useState<string | null>(null)
  const [replacing, setReplacing] = useState(false)
  const [copied, setCopied] = useState(false)
  const [renaming, setRenaming] = useState(false)
  const rename = useMutation({
    mutationFn: (name: string) =>
      send("PATCH", `/api/keys/${apiKey.id}`, { name }),
    onSuccess: () => {
      setRenaming(false)
      client.invalidateQueries({ queryKey: ["keys"] })
    },
  })
  const reveal = useMutation({
    mutationFn: () =>
      apiPost<{ value: string }>(`/api/keys/${apiKey.id}/reveal`),
    onSuccess: (data) => setValue(data.value),
    onError: () => client.invalidateQueries({ queryKey: ["me"] }),
  })
  const replace = useMutation({
    mutationFn: (newValue: string) =>
      send("PATCH", `/api/keys/${apiKey.id}`, { value: newValue }),
    onSuccess: () => {
      setReplacing(false)
      setValue(null)
      client.invalidateQueries({ queryKey: ["keys"] })
    },
  })
  const remove = useMutation({
    mutationFn: () => send("DELETE", `/api/keys/${apiKey.id}`),
    onSuccess: () => client.invalidateQueries({ queryKey: ["keys"] }),
  })
  const error = reveal.error ?? replace.error ?? remove.error ?? rename.error

  function submitRename(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const next = String(
      new FormData(event.currentTarget).get("name") ?? ""
    ).trim()
    if (next && next !== apiKey.name) rename.mutate(next)
    else setRenaming(false)
  }

  function submitReplace(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const next = String(
      new FormData(event.currentTarget).get("value") ?? ""
    ).trim()
    if (next) replace.mutate(next)
  }

  return (
    <li className="flex flex-col gap-3 px-4 py-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex min-w-0 flex-col gap-0.5">
          {renaming ? (
            <form onSubmit={submitRename} className="flex items-center gap-2">
              <Input
                name="name"
                defaultValue={apiKey.name}
                aria-label={`Nuovo nome per ${apiKey.name}`}
                required
                maxLength={100}
                autoFocus
                onKeyDown={(e) => e.key === "Escape" && setRenaming(false)}
              />
              <Button type="submit" size="sm" disabled={rename.isPending}>
                Salva
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => setRenaming(false)}
              >
                Annulla
              </Button>
            </form>
          ) : (
            <span className="flex items-center gap-1 font-medium">
              <span>
                {apiKey.name}{" "}
                <span className="font-normal text-muted-foreground tabular-nums">
                  {apiKey.hint}
                </span>
              </span>
              <Button
                variant="ghost"
                size="icon-xs"
                aria-label={`Rinomina ${apiKey.name}`}
                title="Rinomina"
                onClick={() => setRenaming(true)}
              >
                <PencilIcon />
              </Button>
            </span>
          )}
          {apiKey.description && (
            <span className="text-sm text-muted-foreground">
              {apiKey.description}
            </span>
          )}
          <span className="text-sm text-muted-foreground">
            {apiKey.provider &&
              `Le app la usano tramite Argo: ${PROVIDERS[apiKey.provider]}${apiKey.client_id ? ` (ID ${apiKey.client_id})` : ""}${apiKey.mailbox ? ` · solo la casella ${apiKey.mailbox}` : ""} · dall'app: /argo-api/${apiKey.provider}/… · `}
            {apiKey.used_by.length > 0
              ? `Usata da: ${apiKey.used_by.map(appName).join(", ")}`
              : "Nessuna app indicata"}{" "}
            · cambiata il {date.format(Date.parse(apiKey.updated_at))} da{" "}
            {apiKey.updated_by}
          </span>
        </div>
        <div className="flex shrink-0 flex-wrap gap-2">
          {value === null ? (
            <Button
              variant="outline"
              size="sm"
              disabled={!unlocked || reveal.isPending}
              onClick={() => reveal.mutate()}
            >
              <EyeIcon aria-hidden />
              Mostra
            </Button>
          ) : (
            <Button variant="outline" size="sm" onClick={() => setValue(null)}>
              <EyeOffIcon aria-hidden />
              Nascondi
            </Button>
          )}
          <Button
            variant="outline"
            size="sm"
            onClick={() => setReplacing(!replacing)}
          >
            Sostituisci
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className="text-destructive"
            disabled={remove.isPending}
            onClick={() => {
              if (window.confirm(`Eliminare la chiave «${apiKey.name}»?`))
                remove.mutate()
            }}
          >
            Elimina
          </Button>
        </div>
      </div>
      {value !== null && (
        <div className="flex items-center gap-2">
          <code className="min-w-0 flex-1 rounded-md bg-muted px-3 py-2 font-mono text-sm break-all whitespace-pre-wrap">
            {value}
          </code>
          <Button
            variant="outline"
            size="sm"
            aria-label={`Copia la chiave ${apiKey.name}`}
            onClick={async () => {
              await navigator.clipboard.writeText(value)
              setCopied(true)
              setTimeout(() => setCopied(false), 1500)
            }}
          >
            <CopyIcon aria-hidden />
            {copied ? "Copiata" : "Copia"}
          </Button>
        </div>
      )}
      {replacing && (
        <form
          onSubmit={submitReplace}
          className="flex flex-col gap-2 sm:flex-row"
        >
          {apiKey.provider === "enablebanking" || !apiKey.provider ? (
            <textarea
              name="value"
              required
              spellCheck={false}
              aria-label={`Nuovo valore per ${apiKey.name}`}
              placeholder={
                apiKey.provider
                  ? "-----BEGIN PRIVATE KEY-----"
                  : "Incolla chiavi, ID, note: anche su più righe"
              }
              className={TEXTAREA}
            />
          ) : (
            <Input
              name="value"
              type="password"
              autoComplete="off"
              required
              aria-label={`Nuovo valore per ${apiKey.name}`}
              placeholder="Incolla la nuova chiave"
            />
          )}
          <Button type="submit" size="sm" disabled={replace.isPending}>
            Salva
          </Button>
        </form>
      )}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error.message}
        </p>
      )}
    </li>
  )
}

const UUID = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i

/** Il file .pem di Enable Banking si chiama «<banca> <ID applicazione>.pem»: riempie chiave, ID e nome. */
async function fillFromPem(input: HTMLInputElement) {
  const file = input.files?.[0]
  const form = input.form
  if (!file || !form) return
  const field = (name: string) =>
    form.elements.namedItem(name) as HTMLInputElement | null
  const text = await file.text()
  field("value")!.value = text.trim()
  const id = file.name.match(UUID)?.[0]
  if (id) field("client_id")!.value = id
  const bank = file.name
    .replace(/\.pem$/i, "")
    .replace(UUID, "")
    .trim()
  const name = field("name")!
  if (!name.value) name.value = "Enable Banking " + (bank || id || "")
}

function NewKeyDialog({ apps }: { apps: App[] }) {
  const client = useQueryClient()
  const [open, setOpen] = useState(false)
  const [provider, setProvider] = useState<Provider | "">("")
  const [appKey, setAppKey] = useState("")
  const create = useMutation({
    mutationFn: (body: unknown) => apiPost("/api/keys", body),
    onSuccess: () => client.invalidateQueries({ queryKey: ["keys"] }),
  })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    create.mutate(
      {
        name: String(form.get("name") ?? "").trim(),
        value: String(form.get("value") ?? "").trim(),
        description: String(form.get("description") ?? "").trim(),
        used_by: form.getAll("used_by").map(String),
        provider: provider || null,
        client_id: String(form.get("client_id") ?? "").trim() || null,
        tenant_id: String(form.get("tenant_id") ?? "").trim() || null,
        mailbox: String(form.get("mailbox") ?? "").trim() || null,
        code: String(form.get("code") ?? "").trim() || null,
      },
      {
        onSuccess: () => changeOpen(false),
      }
    )
  }

  function changeOpen(next: boolean) {
    setOpen(next)
    if (!next) {
      setProvider("")
      setAppKey("")
      create.reset()
    }
  }

  return (
    <Dialog open={open} onOpenChange={changeOpen}>
      <DialogTrigger render={<Button />}>
        <PlusIcon aria-hidden />
        Aggiungi una chiave
      </DialogTrigger>
      <DialogContent className="max-h-[calc(100dvh-2rem)] gap-6 overflow-y-auto p-6 sm:max-w-xl">
        <DialogTitle>Aggiungi una chiave</DialogTitle>
        <form onSubmit={submit}>
          <FieldGroup>
            <Field>
              <FieldLabel htmlFor="key-name">Nome</FieldLabel>
              <Input
                id="key-name"
                name="name"
                required
                maxLength={100}
                placeholder="Claude"
              />
            </Field>
            <Field>
              <FieldLabel htmlFor="key-provider">Servizio</FieldLabel>
              <Select
                items={PROVIDER_ITEMS}
                value={provider}
                onValueChange={(next) =>
                  setProvider((next ?? "") as Provider | "")
                }
              >
                <SelectTrigger id="key-provider" className="w-full bg-card">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent alignItemWithTrigger={false}>
                  {PROVIDER_ITEMS.map((item) => (
                    <SelectItem key={item.value} value={item.value}>
                      {item.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <FieldDescription>
                Con un servizio, le app spuntate sotto lo chiamano tramite Argo
                senza mai vedere la chiave.
              </FieldDescription>
            </Field>
            {provider === "graph" && (
              <>
                <Field>
                  <FieldLabel htmlFor="key-tenant-id">ID del tenant</FieldLabel>
                  <Input
                    id="key-tenant-id"
                    name="tenant_id"
                    required
                    maxLength={100}
                    autoComplete="off"
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="key-client-id">
                    ID applicazione (client)
                  </FieldLabel>
                  <Input
                    id="key-client-id"
                    name="client_id"
                    required
                    maxLength={200}
                    autoComplete="off"
                  />
                  <FieldDescription>
                    Tutti e due nella pagina dell&apos;app registrata in
                    Microsoft Entra ID («Panoramica»). Argo chiede da sé il
                    token a Microsoft.
                  </FieldDescription>
                </Field>
                <Field>
                  <FieldLabel htmlFor="key-mailbox">Casella</FieldLabel>
                  <Input
                    id="key-mailbox"
                    name="mailbox"
                    type="email"
                    required
                    maxLength={200}
                    placeholder="scadenze@safetia.it"
                  />
                  <FieldDescription>
                    Le app potranno leggere e scrivere solo da questa casella:
                    Argo rifiuta le chiamate verso le altre.
                  </FieldDescription>
                </Field>
              </>
            )}
            {provider === "centropaghe" && (
              <Field>
                <FieldLabel htmlFor="key-client-id">Utente API</FieldLabel>
                <Input
                  id="key-client-id"
                  name="client_id"
                  required
                  maxLength={200}
                  autoComplete="off"
                />
                <FieldDescription>
                  L&apos;utente delle API di RilevaFullWeb. Argo fa da sé il
                  login e lascia alle app solo la lettura del cartellino.
                </FieldDescription>
              </Field>
            )}
            {provider === "unicredit" && (
              <Field>
                <FieldLabel htmlFor="key-client-id">Terminale</FieldLabel>
                <Input
                  id="key-client-id"
                  name="client_id"
                  required
                  maxLength={16}
                  placeholder="UNI_ECOM"
                  autoComplete="off"
                />
                <FieldDescription>
                  Le app possono solo avviare e verificare un pagamento. Storni
                  e rimborsi restano nel backoffice UniCredit.
                </FieldDescription>
              </Field>
            )}
            {provider === "paypal" && (
              <Field>
                <FieldLabel htmlFor="key-client-id">Client ID</FieldLabel>
                <Input
                  id="key-client-id"
                  name="client_id"
                  required
                  maxLength={200}
                  autoComplete="off"
                />
                <FieldDescription>
                  Il valore della chiave è il Secret. Le app possono solo creare
                  un pagamento e leggere gli incassi, mai rimborsare.
                </FieldDescription>
              </Field>
            )}
            {(provider === "odoo" ||
              provider === "odooweb" ||
              provider === "eplan") && (
              <>
                <Field>
                  <FieldLabel htmlFor="key-tenant-id">
                    {provider !== "eplan"
                      ? "Indirizzo di Odoo"
                      : "Indirizzo del token"}
                  </FieldLabel>
                  <Input
                    id="key-tenant-id"
                    name="tenant_id"
                    type="url"
                    required
                    maxLength={100}
                    pattern="https://.*"
                    placeholder="https://…"
                    autoComplete="off"
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="key-client-id">
                    {provider !== "eplan" ? "Utente (email)" : "Client ID"}
                  </FieldLabel>
                  <Input
                    id="key-client-id"
                    name="client_id"
                    required
                    maxLength={200}
                    autoComplete="off"
                  />
                  <FieldDescription>
                    {provider === "odoo"
                      ? "Le righe $ApiUrl e $Email del vecchio file chiavi. Argo fa da sé il login e lascia alle app solo le letture."
                      : provider === "odooweb"
                        ? "L'utente con cui si entra in Odoo dal browser. Argo fa da sé il login e lascia alle app solo la stampa dei PDF dei documenti."
                        : "Le righe $TokenUrlManuale e $ClientId del vecchio file chiavi. Argo chiede da sé il token e lascia alle app solo le letture (GET)."}
                  </FieldDescription>
                </Field>
              </>
            )}
            {provider === "dropbox" && (
              <>
                <Field>
                  <FieldLabel htmlFor="key-client-id">App key</FieldLabel>
                  <Input
                    id="key-client-id"
                    name="client_id"
                    required
                    maxLength={200}
                    autoComplete="off"
                    value={appKey}
                    onChange={(e) => setAppKey(e.target.value.trim())}
                  />
                  <FieldDescription>
                    Dall'app creata su dropbox.com/developers/apps, scheda
                    Settings.
                  </FieldDescription>
                </Field>
                <Field>
                  <FieldLabel htmlFor="key-tenant-id">Cartella</FieldLabel>
                  <Input
                    id="key-tenant-id"
                    name="tenant_id"
                    required
                    maxLength={500}
                    placeholder="https://www.dropbox.com/scl/fo/…"
                    autoComplete="off"
                  />
                  <FieldDescription>
                    Il link condiviso della cartella (o il suo percorso): le app
                    caricano file solo lì dentro.
                  </FieldDescription>
                </Field>
                <Field>
                  <FieldLabel htmlFor="key-code">
                    Codice dell'autorizzazione
                  </FieldLabel>
                  <Input
                    id="key-code"
                    name="code"
                    required
                    maxLength={500}
                    autoComplete="off"
                  />
                  <FieldDescription>
                    {appKey ? (
                      <a
                        className="underline underline-offset-3"
                        href={`https://www.dropbox.com/oauth2/authorize?client_id=${encodeURIComponent(appKey)}&response_type=code&token_access_type=offline`}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Autorizza su Dropbox
                      </a>
                    ) : (
                      "Scrivi l'App key: comparirà il link per autorizzare"
                    )}
                    , premi «Consenti» e incolla qui il codice. Vale pochi
                    minuti: salva subito.
                  </FieldDescription>
                </Field>
              </>
            )}
            {provider === "enablebanking" && (
              <Field>
                <FieldLabel htmlFor="key-client-id">ID applicazione</FieldLabel>
                <Input
                  id="key-client-id"
                  name="client_id"
                  required
                  maxLength={200}
                  autoComplete="off"
                />
                <FieldDescription>
                  Si trova nel portale di Enable Banking; è anche il nome del
                  file .pem. Caricando il file .pem qui sotto si compila da
                  solo.
                </FieldDescription>
              </Field>
            )}
            <Field>
              <FieldLabel htmlFor="key-value">
                {provider === "enablebanking"
                  ? "Chiave privata (.pem)"
                  : provider === "graph"
                    ? "Segreto client (il «Valore», non l'ID del segreto)"
                    : provider === "cm"
                      ? "Product token"
                      : provider === "centropaghe"
                        ? "Password API"
                        : provider === "odoo"
                          ? "Chiave API ($ClientSecret)"
                          : provider === "odooweb"
                            ? "Password di Odoo ($password)"
                            : provider === "eplan"
                              ? "Segreto client ($ClientSecret)"
                              : provider === "brevo"
                                ? "Chiave API (xkeysib-…)"
                                : provider === "dropbox"
                                  ? "App secret"
                                  : provider === "unicredit"
                                    ? "Chiave di firma (kSig)"
                                    : "Chiave"}
              </FieldLabel>
              {provider === "enablebanking" ? (
                <>
                  <Input
                    type="file"
                    accept=".pem"
                    aria-label="Carica il file .pem"
                    onChange={(e) => void fillFromPem(e.currentTarget)}
                  />
                  <textarea
                    id="key-value"
                    name="value"
                    required
                    spellCheck={false}
                    placeholder="-----BEGIN PRIVATE KEY-----"
                    className={TEXTAREA}
                  />
                </>
              ) : !provider ? (
                <textarea
                  id="key-value"
                  name="value"
                  required
                  spellCheck={false}
                  placeholder="Incolla chiavi, ID, note: anche su più righe"
                  className={TEXTAREA}
                />
              ) : (
                <Input
                  id="key-value"
                  name="value"
                  type="password"
                  autoComplete="off"
                  required
                />
              )}
              <FieldDescription>
                Salvata cifrata. Si rivede con «Mostra».
              </FieldDescription>
            </Field>
            <Field>
              <FieldLabel htmlFor="key-description">
                A cosa serve (facoltativo)
              </FieldLabel>
              <Input id="key-description" name="description" maxLength={1000} />
            </Field>
            {apps.length > 0 && (
              <fieldset className="flex flex-col gap-2">
                <legend className="mb-2 text-sm font-medium">Usata da</legend>
                <div className="flex flex-wrap gap-x-5 gap-y-2">
                  {apps.map((app) => (
                    <label
                      key={app.slug}
                      className="flex items-center gap-2 text-sm"
                    >
                      <input
                        type="checkbox"
                        name="used_by"
                        value={app.slug}
                        className="size-4 accent-primary"
                      />
                      {app.name}
                    </label>
                  ))}
                </div>
              </fieldset>
            )}
            {create.error && (
              <p role="alert" className="text-sm text-destructive">
                {create.error.message}
              </p>
            )}
            <div>
              <Button type="submit" disabled={create.isPending}>
                Aggiungi
              </Button>
            </div>
          </FieldGroup>
        </form>
      </DialogContent>
    </Dialog>
  )
}
