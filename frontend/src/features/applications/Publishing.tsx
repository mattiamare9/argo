import { useQuery, useQueryClient } from "@tanstack/react-query"
import {
  ExternalLinkIcon,
  LockKeyholeIcon,
  SmartphoneIcon,
  UploadIcon,
} from "lucide-react"
import { useRef, useState } from "react"

import { Button, buttonVariants } from "@/components/ui/button"
import { useMe } from "@/features/auth/api"
import { apiGet, apiPost, ApiError } from "@/lib/api"

type Release = {
  id: string
  published_at: string
  published_by: string
  filename: string
  size: number
  files: number
}

type Site = {
  configured: boolean
  source: "none" | "argo" | "external"
  current: Release | null
  previous: Release | null
}

export type InternalApp = {
  id: string
  slug: string
  name: string
  enabled: boolean
  config: { url?: string; apk_url?: string }
  domain: string | null
}

const CONFIRM_URL = "/api/auth/login?next=/applicazioni&confirm=1"
const MAX_MB = 150
const when = new Intl.DateTimeFormat("it-IT", {
  dateStyle: "medium",
  timeStyle: "short",
})
const mb = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 1 })

function size(bytes: number): string {
  return bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${mb.format(bytes / 1024 / 1024)} MB`
}

/** PUT del file com'è (niente multipart) con avanzamento: fetch non lo dà per l'invio. */
function upload(
  url: string,
  file: File,
  onProgress: (percent: number) => void
): Promise<Site> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open("PUT", `${url}?filename=${encodeURIComponent(file.name)}`)
    xhr.setRequestHeader("X-Argo-CSRF", "1")
    xhr.setRequestHeader("Content-Type", "application/octet-stream")
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable)
        onProgress(Math.round((event.loaded / event.total) * 100))
    }
    xhr.onload = () => {
      const body = (() => {
        try {
          return JSON.parse(xhr.responseText)
        } catch {
          return null
        }
      })()
      if (xhr.status >= 200 && xhr.status < 300) resolve(body)
      else
        reject(new ApiError(xhr.status, body?.detail ?? `Errore ${xhr.status}`))
    }
    xhr.onerror = () =>
      reject(new ApiError(0, "Connessione interrotta durante il caricamento"))
    xhr.send(file)
  })
}

/** Pubblicazione delle app interne statiche: si carica uno .zip o un .html e va online. */
export function Publishing({ apps }: { apps: InternalApp[] }) {
  const me = useMe()
  const confirmedUntil = me.data?.confirmed_until
    ? new Date(me.data.confirmed_until)
    : null
  const confirmed = confirmedUntil !== null && confirmedUntil > new Date()

  return (
    <section aria-labelledby="pubblicazione" className="flex flex-col gap-3">
      <div className="flex flex-col gap-1">
        <h2 id="pubblicazione" className="text-base font-semibold">
          Pubblicazione
        </h2>
        <p className="max-w-[70ch] text-sm text-muted-foreground">
          Carica l&apos;app fatta con Claude Desktop: uno .zip con index.html,
          oppure un solo file .html (fino a {MAX_MB} MB). Va online subito, solo
          per i ruoli spuntati qui sopra. La versione precedente resta a un
          clic.
        </p>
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
          {confirmed
            ? "Puoi pubblicare per 10 minuti dalla conferma con la passkey."
            : "Per pubblicare conferma con la passkey: vale 10 minuti."}
        </span>
        {!confirmed && (
          <a href={CONFIRM_URL} className={buttonVariants({ size: "sm" })}>
            Conferma con passkey
          </a>
        )}
      </div>
      {apps.length === 0 ? (
        <p className="text-muted-foreground">Nessuna app interna.</p>
      ) : (
        <ul className="flex flex-col divide-y rounded-lg border bg-card">
          {apps.map((app) => (
            <SiteRow key={app.id} app={app} confirmed={confirmed} />
          ))}
        </ul>
      )}
    </section>
  )
}

/** Dominio di terzo livello dell'app, sotto il nome nelle due liste. */
export function Domain({
  app,
}: {
  app: Pick<InternalApp, "domain" | "config">
}) {
  if (!app.domain) return null
  return (
    <a
      href={app.config.url ?? `https://${app.domain}`}
      target="_blank"
      rel="noreferrer"
      className="block w-fit text-xs font-normal text-muted-foreground hover:underline"
    >
      {app.domain}
    </a>
  )
}

function SiteRow({ app, confirmed }: { app: InternalApp; confirmed: boolean }) {
  const url = `/api/applications/${app.id}/site`
  const client = useQueryClient()
  const site = useQuery({
    queryKey: ["site", app.id],
    queryFn: () => apiGet<Site>(url),
  })
  const input = useRef<HTMLInputElement>(null)
  const [progress, setProgress] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [done, setDone] = useState<string | null>(null)

  async function run(action: () => Promise<Site>, message: string) {
    setError(null)
    setDone(null)
    try {
      client.setQueryData(["site", app.id], await action())
      setDone(message)
      client.invalidateQueries({ queryKey: ["applications"] }) // indirizzo alla prima
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setProgress(null)
    }
  }

  function chosen(file: File | undefined) {
    if (!file) return
    if (file.size > MAX_MB * 1024 * 1024) {
      setError(`Il file supera i ${MAX_MB} MB`)
      return
    }
    // Ogni riga ha il suo bottone: si conferma per non mettere un'app al posto di un'altra.
    const where = app.config.url ? ` (${app.config.url})` : ""
    if (!window.confirm(`Pubblicare «${file.name}» come ${app.name}${where}?`))
      return
    setProgress(0)
    run(() => upload(url, file, setProgress), "Nuova versione online.")
  }

  const data = site.data
  const external = data?.source === "external"
  const busy = progress !== null
  const canAct = confirmed && !busy && data?.configured && !external

  return (
    <li className="flex flex-col gap-3 px-4 py-4 lg:flex-row lg:items-center lg:justify-between">
      <div className="flex min-w-0 flex-col gap-0.5">
        <span className="font-medium">
          {app.name}
          {!app.enabled && (
            <span className="font-normal text-muted-foreground">
              {" "}
              · sospesa
            </span>
          )}
        </span>
        <Domain app={app} />
        <span className="text-sm text-muted-foreground">
          {site.isPending
            ? "…"
            : site.isError
              ? site.error.message
              : !data?.configured
                ? "Pubblicazione non configurata su questo server."
                : external
                  ? "Pubblicata da GitHub: si aggiorna da lì, non da Argo."
                  : data.current
                    ? `Online dal ${when.format(new Date(data.current.published_at))} · ${data.current.published_by} · ${size(data.current.size)}`
                    : "Non ancora pubblicata."}
        </span>
        {busy && (
          <span className="flex items-center gap-2 text-sm">
            <progress
              max={100}
              value={progress}
              aria-label={`Caricamento di ${app.name}`}
              className="h-1.5 w-40 accent-primary"
            />
            {progress < 100 ? `${progress}%` : "Controllo e pubblicazione…"}
          </span>
        )}
        <span aria-live="polite" className="text-sm empty:hidden">
          {error && (
            <span role="alert" className="text-destructive">
              {error}
            </span>
          )}
          {done && !error && <span className="text-line">{done}</span>}
        </span>
      </div>
      <div className="flex flex-wrap gap-2">
        {app.config.url && data?.source !== "none" && (
          <a
            href={app.config.url}
            target="_blank"
            rel="noreferrer"
            className={buttonVariants({ variant: "ghost", size: "sm" })}
          >
            Apri
            <ExternalLinkIcon aria-hidden />
          </a>
        )}
        {app.config.apk_url && (
          <a
            href={app.config.apk_url}
            target="_blank"
            rel="noreferrer"
            className={buttonVariants({ variant: "ghost", size: "sm" })}
          >
            App Android
            <SmartphoneIcon aria-hidden />
          </a>
        )}
        {data?.previous && !external && (
          <Button
            variant="outline"
            size="sm"
            disabled={!canAct}
            onClick={() =>
              window.confirm(
                `Rimettere online la versione del ${when.format(new Date(data.previous!.published_at))}?`
              ) &&
              run(
                () => apiPost<Site>(`${url}/rollback`),
                "Versione precedente di nuovo online."
              )
            }
          >
            Torna alla precedente
          </Button>
        )}
        {!external && data?.configured && (
          <>
            <input
              ref={input}
              type="file"
              accept=".zip,.html,.htm"
              hidden
              onChange={(event) => {
                chosen(event.target.files?.[0])
                event.target.value = "" // stesso file di nuovo: riparte
              }}
            />
            <Button
              size="sm"
              disabled={!canAct}
              onClick={() => input.current?.click()}
            >
              <UploadIcon aria-hidden />
              {data.current ? "Carica nuova versione" : "Carica l'app"}
            </Button>
          </>
        )}
      </div>
    </li>
  )
}
