import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  CircleDashedIcon,
  GlobeIcon,
  NotebookPenIcon,
  NotebookTextIcon,
} from "lucide-react"
import { useState, type FormEvent } from "react"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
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
import { Skeleton } from "@/components/ui/skeleton"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { useMe } from "@/features/auth/api"
import { Domain, Publishing } from "@/features/applications/Publishing"
import { useRoles, type Role } from "@/features/employees/roles"
import { apiGet, apiPost, ApiError } from "@/lib/api"

type Connector = "manual" | "scim" | "sso"

type Application = {
  id: string
  slug: string
  name: string
  connector: Connector
  config: {
    base_url?: string
    notes?: string
    url?: string
    apk_url?: string
    servizio?: string // servizio sulla VPS sempre acceso, riparte da solo
  }
  domain: string | null
  has_secret: boolean
  enabled: boolean
  roles: string[]
}

const ADMIN_ROLE = "admin" // vede sempre tutte le app interne

const CONNECTOR_LABEL: Record<Connector, string> = {
  manual: "Manuale: Argo ti chiede di farlo e lo registra",
  scim: "Automatico (SCIM 2.0)",
  sso: "App interna: si entra con il login Argo",
}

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

function useApplications() {
  return useQuery({
    queryKey: ["applications"],
    queryFn: () => apiGet<Application[]>("/api/applications"),
  })
}

export function ApplicationsPage() {
  const apps = useApplications()
  const me = useMe()
  const isAdmin = me.data?.roles.includes("iam-admin") ?? false

  return (
    <div className="flex flex-col gap-8 px-4 py-8 md:px-12 md:py-14">
      <div className="flex flex-col gap-2">
        <h1 className="text-4xl font-bold tracking-[-0.03em]">Applicazioni</h1>
        <p className="max-w-[60ch] text-muted-foreground">
          Le app interne si aprono con il login Argo a chi ha un ruolo ammesso.
          I programmi con account propri ricevono una chiave nel quadro: quando
          un dipendente esce, Argo la chiude o ti chiede di farlo.
        </p>
      </div>

      {apps.data && (
        <RoleMatrix
          apps={apps.data.filter((a) => a.connector === "sso")}
          isAdmin={isAdmin}
        />
      )}

      {apps.data && (
        <Publishing apps={apps.data.filter((a) => a.connector === "sso")} />
      )}

      {apps.isPending ? (
        <Skeleton className="h-40 w-full" />
      ) : apps.isError ? (
        <p role="alert" className="text-destructive">
          {apps.error.message}
        </p>
      ) : (
        <section
          aria-labelledby="account-propri"
          className="flex flex-col gap-3"
        >
          <h2 id="account-propri" className="text-base font-semibold">
            Programmi con account propri
          </h2>
          {apps.data.some((a) => a.connector !== "sso") ? (
            <ul className="flex flex-col divide-y rounded-lg border bg-card">
              {apps.data
                .filter((a) => a.connector !== "sso")
                .map((app) => (
                  <ApplicationRow key={app.id} app={app} isAdmin={isAdmin} />
                ))}
            </ul>
          ) : (
            <p className="text-muted-foreground">
              Nessuno: i programmi comprati si aggiungono qui.
            </p>
          )}
        </section>
      )}

      {isAdmin && <NewApplicationForm />}
    </div>
  )
}

/** La matrice del pannello app: chi apre cosa. Ogni clic salva subito. */
function RoleMatrix({
  apps,
  isAdmin,
}: {
  apps: Application[]
  isAdmin: boolean
}) {
  const roles = useRoles()
  const client = useQueryClient()
  const save = useMutation({
    mutationFn: ({ app, roles }: { app: Application; roles: string[] }) =>
      send("PATCH", `/api/applications/${app.id}`, { roles }),
    onSettled: () => client.invalidateQueries({ queryKey: ["applications"] }),
  })
  const columns: Role[] = roles.data ?? []

  function flip(app: Application, slug: string) {
    const next = app.roles.includes(slug)
      ? app.roles.filter((r) => r !== slug)
      : [...app.roles, slug]
    save.mutate({ app, roles: next })
  }

  return (
    <section aria-labelledby="app-interne" className="flex flex-col gap-3">
      <div className="flex flex-col gap-1">
        <h2 id="app-interne" className="text-base font-semibold">
          App interne e ruoli
        </h2>
        <p className="max-w-[70ch] text-sm text-muted-foreground">
          Spunta i ruoli che possono aprire ogni app. Admin le apre tutte. I
          permessi si aggiornano entro un minuto per chi ha già un accesso.
        </p>
      </div>
      {apps.length === 0 ? (
        <p className="text-muted-foreground">
          Nessuna app interna: aggiungila qui sotto come «App interna».
        </p>
      ) : (
        <div className="overflow-x-auto rounded-lg border bg-card">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b">
                <th className="sticky left-0 bg-card px-3 py-2 text-left font-medium">
                  App
                </th>
                <th
                  scope="col"
                  className="px-2 py-2 text-center align-bottom text-xs font-medium"
                >
                  Online
                </th>
                <th
                  scope="col"
                  className="px-2 py-2 text-center align-bottom text-xs font-medium"
                >
                  Note
                </th>
                {columns.map((role) => (
                  <th
                    key={role.slug}
                    scope="col"
                    className="px-2 py-2 text-center align-bottom text-xs font-medium"
                  >
                    {role.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {apps.map((app) => (
                <tr key={app.id} className="border-b last:border-b-0">
                  <th
                    scope="row"
                    className="sticky left-0 bg-card px-3 py-2 text-left font-medium whitespace-nowrap"
                  >
                    {app.name}
                    {app.config.servizio && (
                      <SempreAttiva servizio={app.config.servizio} />
                    )}
                    {!app.enabled && (
                      <span className="font-normal text-muted-foreground">
                        {" "}
                        · sospesa
                      </span>
                    )}
                    <Domain app={app} />
                  </th>
                  <td className="px-2 py-2 text-center">
                    <Online app={app} />
                  </td>
                  <td className="px-2 py-2 text-center">
                    <Notes app={app} isAdmin={isAdmin} />
                  </td>
                  {columns.map((role) => {
                    const admin = role.slug === ADMIN_ROLE
                    return (
                      <td key={role.slug} className="px-2 py-2 text-center">
                        <input
                          type="checkbox"
                          className="size-4 accent-primary"
                          aria-label={`${role.name} apre ${app.name}`}
                          checked={admin || app.roles.includes(role.slug)}
                          disabled={admin || !isAdmin || save.isPending}
                          onChange={() => flip(app, role.slug)}
                        />
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {save.isError && (
        <p role="alert" className="text-sm text-destructive">
          {save.error.message}
        </p>
      )}
    </section>
  )
}

function ApplicationRow({
  app,
  isAdmin,
}: {
  app: Application
  isAdmin: boolean
}) {
  const client = useQueryClient()
  const toggle = useMutation({
    mutationFn: () =>
      send("PATCH", `/api/applications/${app.id}`, { enabled: !app.enabled }),
    onSettled: () => client.invalidateQueries(),
  })
  return (
    <li className="flex flex-col gap-2 px-4 py-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex min-w-0 flex-col">
        <span className="font-medium">
          {app.name}
          {!app.enabled && (
            <span className="font-normal text-muted-foreground">
              {" "}
              · sospesa
            </span>
          )}
        </span>
        <span className="text-sm text-muted-foreground">
          {CONNECTOR_LABEL[app.connector]}
          {app.connector === "scim" &&
            ` · ${app.config.base_url} · token ${app.has_secret ? "impostato" : "mancante"}`}
        </span>
        {toggle.error && (
          <span role="alert" className="text-sm text-destructive">
            {toggle.error.message}
          </span>
        )}
      </div>
      {isAdmin && (
        <Button
          variant="outline"
          size="sm"
          disabled={toggle.isPending}
          onClick={() => toggle.mutate()}
        >
          {app.enabled ? "Sospendi" : "Riattiva"}
        </Button>
      )}
    </li>
  )
}

function NewApplicationForm() {
  const client = useQueryClient()
  const [connector, setConnector] = useState<Connector>("sso")
  const create = useMutation({
    mutationFn: (body: unknown) => apiPost("/api/applications", body),
    onSuccess: () => client.invalidateQueries(),
  })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const text = (key: string) => String(form.get(key) ?? "").trim()
    create.mutate(
      {
        slug: text("slug"),
        name: text("name"),
        connector,
        config:
          connector === "scim"
            ? { base_url: text("base_url") }
            : connector === "sso"
              ? text("url")
                ? { url: text("url") }
                : {}
              : text("notes")
                ? { notes: text("notes") }
                : {},
        ...(connector === "scim" && text("secret")
          ? { secret: text("secret") }
          : {}),
      },
      { onSuccess: () => (event.target as HTMLFormElement).reset() }
    )
  }

  return (
    <section
      aria-labelledby="nuova-app"
      className="flex max-w-xl flex-col gap-4"
    >
      <h2 id="nuova-app" className="text-base font-semibold">
        Aggiungi un'applicazione
      </h2>
      <form onSubmit={submit}>
        <FieldGroup>
          <Field>
            <FieldLabel htmlFor="app-name">Nome</FieldLabel>
            <Input id="app-name" name="name" required maxLength={200} />
          </Field>
          <Field>
            <FieldLabel htmlFor="app-slug">Identificativo</FieldLabel>
            <Input
              id="app-slug"
              name="slug"
              required
              pattern="[a-z0-9-]+"
              maxLength={63}
            />
            <FieldDescription>
              Minuscole, numeri e trattini, es. fattura-facile.
            </FieldDescription>
          </Field>
          <Field>
            <FieldLabel>Tipo</FieldLabel>
            <ToggleGroup
              aria-label="Tipo di connettore"
              variant="outline"
              value={[connector]}
              onValueChange={(value) =>
                value[0] && setConnector(value[0] as Connector)
              }
            >
              <ToggleGroupItem value="sso">App interna</ToggleGroupItem>
              <ToggleGroupItem value="manual">Manuale</ToggleGroupItem>
              <ToggleGroupItem value="scim">SCIM 2.0</ToggleGroupItem>
            </ToggleGroup>
          </Field>
          {connector === "sso" ? (
            <Field>
              <FieldLabel htmlFor="app-link">
                Indirizzo (facoltativo)
              </FieldLabel>
              <Input
                id="app-link"
                name="url"
                type="url"
                placeholder="https://sopralluogo.safetia.it"
              />
              <FieldDescription>
                I ruoli ammessi si spuntano nella tabella qui sopra.
              </FieldDescription>
            </Field>
          ) : connector === "scim" ? (
            <>
              <Field>
                <FieldLabel htmlFor="app-url">Indirizzo SCIM</FieldLabel>
                <Input
                  id="app-url"
                  name="base_url"
                  type="url"
                  required
                  placeholder="https://app.example.com/scim/v2"
                />
              </Field>
              <Field>
                <FieldLabel htmlFor="app-secret">Token</FieldLabel>
                <Input
                  id="app-secret"
                  name="secret"
                  type="password"
                  autoComplete="off"
                />
                <FieldDescription>
                  Salvato cifrato, non verrà più mostrato.
                </FieldDescription>
              </Field>
            </>
          ) : (
            <Field>
              <FieldLabel htmlFor="app-notes">
                Istruzioni (facoltative)
              </FieldLabel>
              <Input id="app-notes" name="notes" maxLength={500} />
            </Field>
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
    </section>
  )
}

/** Pallino verde che «respira»: l'app ha un servizio sempre acceso sulla VPS. */
function SempreAttiva({ servizio }: { servizio: string }) {
  return (
    <span
      role="img"
      aria-label={`Sempre attiva: ${servizio}`}
      title={`Sempre attiva sulla VPS, riparte da sola: ${servizio}`}
      className="relative ml-2 inline-flex size-2 align-middle"
    >
      <span className="absolute inline-flex size-full animate-ping rounded-full bg-emerald-400 opacity-60 [animation-duration:2.4s] motion-reduce:hidden" />
      <span className="relative inline-flex size-2 rounded-full bg-emerald-500" />
    </span>
  )
}

type Site = { configured: boolean; source: "none" | "argo" | "external" }

/** Stessa query di «Pubblicazione» (chiave ["site", id]): una sola richiesta per app. */
function Online({ app }: { app: Application }) {
  const site = useQuery({
    queryKey: ["site", app.id],
    queryFn: () => apiGet<Site>(`/api/applications/${app.id}/site`),
  })
  if (!site.data?.configured) return null
  const label =
    site.data.source === "external"
      ? "Pubblicata da GitHub"
      : site.data.source === "argo"
        ? "Pubblicata da Argo"
        : "Non ancora pubblicata"
  const Icon = site.data.source === "none" ? CircleDashedIcon : GlobeIcon
  return (
    <span role="img" aria-label={`${app.name}: ${label}`} title={label}>
      <Icon
        aria-hidden
        className={`mx-auto size-4 ${site.data.source === "none" ? "text-muted-foreground" : "text-line"}`}
      />
    </span>
  )
}

/** Blocco note dell'app (config.notes): pieno e colorato se c'è scritto qualcosa. */
function Notes({ app, isAdmin }: { app: Application; isAdmin: boolean }) {
  const notes = app.config.notes ?? ""
  const [open, setOpen] = useState(false)
  const [text, setText] = useState(notes)
  const client = useQueryClient()
  const save = useMutation({
    mutationFn: (value: string) => {
      const config: Application["config"] = { ...app.config, notes: value }
      if (!value) delete config.notes // vuote: la chiave sparisce
      return send("PATCH", `/api/applications/${app.id}`, { config })
    },
    onSuccess: () => setOpen(false),
    onSettled: () => client.invalidateQueries({ queryKey: ["applications"] }),
  })
  const Icon = notes ? NotebookTextIcon : NotebookPenIcon

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next)
        if (next) setText(notes)
        save.reset()
      }}
    >
      <DialogTrigger
        render={
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`Note di ${app.name}${notes ? " (ci sono note)" : ""}`}
            title={notes ? notes.slice(0, 200) : "Nessuna nota"}
          />
        }
      >
        <Icon
          aria-hidden
          className={
            notes ? "text-pending-foreground" : "text-muted-foreground"
          }
        />
      </DialogTrigger>
      <DialogContent className="gap-4 p-6 sm:max-w-xl">
        <DialogTitle>Note · {app.name}</DialogTitle>
        <DialogDescription>
          Promemoria su questa app: cosa cambiare, a chi chiedere, idee.
        </DialogDescription>
        <textarea
          aria-label={`Note di ${app.name}`}
          className="min-h-48 w-full rounded-md border bg-transparent px-3 py-2 text-sm"
          value={text}
          readOnly={!isAdmin}
          maxLength={5000}
          onChange={(event) => setText(event.target.value)}
        />
        {save.isError && (
          <p role="alert" className="text-sm text-destructive">
            {save.error.message}
          </p>
        )}
        {isAdmin && (
          <div className="flex justify-end">
            <Button
              disabled={save.isPending || text.trim() === notes}
              onClick={() => save.mutate(text.trim())}
            >
              Salva
            </Button>
          </div>
        )}
      </DialogContent>
    </Dialog>
  )
}
