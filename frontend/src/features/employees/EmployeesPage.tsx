import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query"
import { ChevronRightIcon, CircleHelpIcon, SearchIcon } from "lucide-react"
import { useDeferredValue, useState } from "react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  Popover,
  PopoverContent,
  PopoverTitle,
  PopoverTrigger,
} from "@/components/ui/popover"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { RoleSelect, type RoleState } from "@/features/employees/roles"
import { apiGet, apiPost } from "@/lib/api"
import { cn } from "@/lib/utils"

type Employee = {
  id: string
  employee_id: string
  email: string
  first_name: string
  last_name: string
  status: "ACTIVE" | "INACTIVE"
  status_changed_at: string
  created_at: string
  access: "none" | "granted" | "review" | "own"
  own_account: string | null
  name_review_from: string | null
  roles: string[]
  role_state: RoleState
}

type EmployeePage = {
  items: Employee[]
  total: number
  page: number
  page_size: number
}

// "Da invitare": attivi senza accesso e non segnati "Nessun ruolo", dagli ultimi arrivati.
type Filter = "all" | "invite" | "invited" | "INACTIVE"

const PAGE_SIZE = 25
const TO_INVITE = "status=ACTIVE&access=none&role_state=not_none"
const date = new Intl.DateTimeFormat("it-IT", { dateStyle: "medium" })

function useEmployees(search: string, filter: Filter | null, page: number) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(PAGE_SIZE),
  })
  if (search) params.set("search", search)
  if (filter === "INACTIVE") params.set("status", "INACTIVE")
  if (filter === "invited") {
    params.set("status", "ACTIVE")
    params.set("access", "granted")
  }
  if (filter === "invite") {
    params.set("status", "ACTIVE")
    params.set("access", "none")
    params.set("role_state", "not_none")
    params.set("sort", "newest")
  }
  return useQuery({
    queryKey: ["employees", search, filter, page],
    queryFn: () => apiGet<EmployeePage>(`/api/employees?${params}`),
    placeholderData: keepPreviousData,
    enabled: filter !== null,
  })
}

function useInvite() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (ids: string[]) =>
      apiPost<{ invited: number }>("/api/provisioning/invitations", {
        employee_ids: ids,
      }),
    onSettled: () => client.invalidateQueries({ queryKey: ["employees"] }),
  })
}

/** Rimanda la mail della passkey a chi è già invitato: un clic, una conferma. */
function ResendInvite({ employee }: { employee: Employee }) {
  const name = `${employee.first_name} ${employee.last_name}`
  const resend = useMutation({
    mutationFn: () =>
      apiPost(`/api/provisioning/invitations/${employee.employee_id}/resend`),
  })
  if (resend.isSuccess) return <span className="text-line">Mail reinviata</span>
  return (
    <span className="flex flex-col items-start gap-1">
      <Button
        size="sm"
        variant="outline"
        disabled={resend.isPending}
        aria-label={`Reinvia l'invito a ${name}`}
        onClick={() =>
          window.confirm(
            `Rimandare la mail per la passkey a ${employee.email}?`
          ) && resend.mutate()
        }
      >
        Reinvia
      </Button>
      {resend.isError && (
        <span role="alert" className="text-sm text-destructive">
          {resend.error.message}
        </span>
      )}
    </span>
  )
}

function accessLabel(e: Employee): string {
  if (e.access === "own") return `Usa già l'account ${e.own_account}`
  if (e.status === "INACTIVE") return "—"
  if (e.access === "review") return "Sospeso: verifica il nome"
  return e.access === "granted" ? "Invitato" : "Da invitare"
}

/** Le regole di invito e sospensione, a portata di clic per chi amministra. */
function AccessRules() {
  return (
    <Popover>
      <PopoverTrigger
        render={
          <Button
            variant="ghost"
            size="icon"
            aria-label="Come funzionano gli accessi"
            className="text-muted-foreground"
          />
        }
      >
        <CircleHelpIcon aria-hidden />
      </PopoverTrigger>
      <PopoverContent
        align="start"
        className="w-[min(26rem,calc(100vw-2rem))] gap-3 p-4 text-sm leading-relaxed"
      >
        <PopoverTitle className="text-base font-semibold">
          Come funzionano gli accessi
        </PopoverTitle>
        <ul className="flex list-disc flex-col gap-2 pl-4 marker:text-muted-foreground">
          <li>
            <strong>Nuovi dipendenti.</strong> Argo li legge da EduPLANWeb e li
            mette tra quelli da invitare, dai più recenti. Nessun account e
            nessuna email finché non li inviti.
          </li>
          <li>
            <strong>Ruolo.</strong> Decide quali app interne si aprono: va
            scelto prima dell&apos;invito. Cambiarlo aggiorna i permessi entro
            un minuto. <em>Nessun ruolo</em> toglie la persona da quelle da
            invitare.
          </li>
          <li>
            <strong>Invito.</strong> Crea l&apos;account e manda l&apos;email
            per registrare la passkey. Cancella prima ogni vecchia passkey
            dell&apos;account.
          </li>
          <li>
            <strong>Nome cambiato.</strong> Se un account con accesso cambia
            nome o cognome (per esempio perché è stato riassegnato),
            l&apos;accesso viene sospeso subito. Scegli tu:{" "}
            <em>stessa persona</em> lo riattiva, <em>persona diversa</em> lo
            lascia chiuso e la persona torna da invitare. Maiuscole e spazi non
            contano.
          </li>
          <li>
            <strong>Uscita.</strong> Quando in EduPLANWeb una persona diventa
            non attiva, Argo chiude il suo accesso. Se rientra, va invitata di
            nuovo.
          </li>
          <li>
            <strong>Programmi aziendali.</strong> A ogni uscita Argo crea anche
            i passi per chiudere gli account nei programmi registrati in
            Applicazioni, pure per chi non è mai stato invitato.
          </li>
        </ul>
      </PopoverContent>
    </Popover>
  )
}

/** Account il cui nome è cambiato nella fonte mentre aveva un accesso: sospeso finché non decidi. */
function NameReviews() {
  const client = useQueryClient()
  const reviews = useQuery({
    queryKey: ["employees", "review"],
    queryFn: () =>
      apiGet<EmployeePage>("/api/employees?access=review&page_size=100"),
  })
  const decide = useMutation({
    mutationFn: ({ id, same }: { id: string; same: boolean }) =>
      apiPost(`/api/provisioning/name-reviews/${encodeURIComponent(id)}`, {
        same_person: same,
      }),
    onSettled: () => client.invalidateQueries({ queryKey: ["employees"] }),
  })
  const items = reviews.data?.items ?? []
  if (items.length === 0) return null
  return (
    <section
      aria-labelledby="name-reviews"
      className="flex flex-col gap-3 rounded-lg border border-pending bg-pending-soft p-4"
    >
      <h2 id="name-reviews" className="font-semibold text-pending-foreground">
        Nomi cambiati: accesso sospeso
      </h2>
      <p className="max-w-[70ch] text-sm text-pending-foreground">
        Nella fonte questi account hanno un nome diverso da chi li usava. Se è
        la stessa persona (es. un errore corretto) l&apos;accesso riprende; se è
        un&apos;altra persona l&apos;accesso resta chiuso e potrai invitarla da
        capo.
      </p>
      <ul className="flex flex-col gap-2">
        {items.map((e) => (
          <li
            key={e.id}
            className="flex flex-col gap-2 rounded-md bg-card p-3 sm:flex-row sm:items-center sm:justify-between"
          >
            <span>
              <span className="text-muted-foreground tabular-nums">
                {e.employee_id}
              </span>{" "}
              era <strong>{e.name_review_from}</strong>, ora{" "}
              <strong>
                {e.first_name} {e.last_name}
              </strong>
            </span>
            <span className="flex gap-2">
              <Button
                size="sm"
                variant="outline"
                disabled={decide.isPending}
                onClick={() => decide.mutate({ id: e.employee_id, same: true })}
              >
                Stessa persona
              </Button>
              <Button
                size="sm"
                variant="outline"
                disabled={decide.isPending}
                onClick={() =>
                  decide.mutate({ id: e.employee_id, same: false })
                }
              >
                Persona diversa
              </Button>
            </span>
          </li>
        ))}
      </ul>
      {decide.isError && (
        <p role="alert" className="text-sm text-destructive">
          {decide.error.message}
        </p>
      )}
    </section>
  )
}

/** Chi ha "Nessun ruolo": fuori dagli inviti, ma a un clic per cambiare idea. */
function NotToInvite() {
  const hidden = useQuery({
    queryKey: ["employees", "not-to-invite"],
    queryFn: () =>
      apiGet<EmployeePage>(
        "/api/employees?status=ACTIVE&access=none&role_state=none&page_size=100"
      ),
  })
  const items = hidden.data?.items ?? []
  if (items.length === 0) return null
  return (
    <details className="group rounded-lg border bg-card">
      <summary className="flex cursor-pointer list-none items-center gap-2 rounded-lg px-4 py-3 text-sm font-medium text-muted-foreground hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring [&::-webkit-details-marker]:hidden">
        <ChevronRightIcon
          aria-hidden
          className="size-4 transition-transform group-open:rotate-90"
        />
        Non da invitare: {items.length}{" "}
        {items.length === 1 ? "persona" : "persone"} con «Nessun ruolo»
      </summary>
      <ul className="flex flex-col border-t">
        {items.map((e) => (
          <li
            key={e.id}
            className="flex flex-col gap-2 border-b px-4 py-2 last:border-b-0 sm:flex-row sm:items-center sm:justify-between"
          >
            <span className="text-sm">
              <span className="font-medium">
                {e.first_name} {e.last_name}
              </span>{" "}
              <span className="text-muted-foreground">{e.email}</span>
            </span>
            <RoleSelect
              employeeId={e.employee_id}
              name={`${e.first_name} ${e.last_name}`}
              roles={e.roles}
              state={e.role_state}
            />
          </li>
        ))}
      </ul>
    </details>
  )
}

export function EmployeesPage() {
  const [search, setSearch] = useState("")
  const [chosen, setChosen] = useState<Filter | null>(null)
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const deferredSearch = useDeferredValue(search.trim())
  const toInvite = useQuery({
    queryKey: ["employees", "to-invite-count"],
    queryFn: () =>
      apiGet<EmployeePage>(`/api/employees?${TO_INVITE}&page_size=1`),
  })
  const waiting = toInvite.data?.total ?? 0
  // Si apre dove serve: su chi è da invitare, finché c'è qualcuno.
  const filter: Filter | null =
    chosen ?? (toInvite.isPending ? null : waiting > 0 ? "invite" : "all")
  const employees = useEmployees(deferredSearch, filter, page)
  const invite = useInvite()
  const pages = employees.data
    ? Math.max(1, Math.ceil(employees.data.total / PAGE_SIZE))
    : 1
  const inviting = filter === "invite"
  // Si invita solo chi ha un ruolo: senza, nessuna app si aprirebbe.
  const pageIds =
    employees.data?.items
      .filter((e) => e.role_state === "set")
      .map((e) => e.employee_id) ?? []
  const allOnPage =
    pageIds.length > 0 && pageIds.every((id) => selected.has(id))

  function toggle(id: string) {
    const next = new Set(selected)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setSelected(next)
  }

  function show(next: Filter) {
    setChosen(next)
    setPage(1)
    setSelected(new Set())
  }

  function sendInvites(ids: string[]) {
    invite.mutate(ids, { onSuccess: () => setSelected(new Set()) })
  }

  return (
    <div className="flex flex-col gap-6 px-4 py-8 md:px-12 md:py-14">
      <div className="flex flex-col gap-2">
        <div className="flex items-center gap-2">
          <h1 className="text-4xl font-bold tracking-[-0.03em]">Dipendenti</h1>
          <AccessRules />
        </div>
        <p className="max-w-[60ch] text-muted-foreground">
          Puoi modificare lo stato degli utenti su Eduplan. Argo rifletterà le
          modifiche. Invita un utente per mandargli mail e passkey di
          registrazione.
        </p>
      </div>

      <NameReviews />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative sm:w-80">
          <SearchIcon
            aria-hidden
            className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            aria-label="Cerca per nome, email o codice"
            placeholder="Cerca per nome, email o codice"
            className="pl-8"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value)
              setPage(1)
            }}
          />
        </div>
        <ToggleGroup
          aria-label="Filtra"
          variant="outline"
          value={filter ? [filter] : []}
          onValueChange={(value) => {
            if (value[0]) show(value[0] as Filter)
          }}
        >
          <ToggleGroupItem value="invite">
            Da invitare
            {waiting > 0 && (
              <span className="rounded-full bg-primary px-1.5 text-xs leading-5 font-semibold text-primary-foreground tabular-nums">
                {waiting}
              </span>
            )}
          </ToggleGroupItem>
          <ToggleGroupItem value="invited">Invitati</ToggleGroupItem>
          <ToggleGroupItem value="all">Tutti</ToggleGroupItem>
          <ToggleGroupItem value="INACTIVE">Non attivi</ToggleGroupItem>
        </ToggleGroup>
      </div>

      {inviting && (employees.data?.items.length ?? 0) > 0 && (
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:gap-4">
          <Button
            disabled={selected.size === 0 || invite.isPending}
            onClick={() => sendInvites([...selected])}
          >
            {selected.size === 0
              ? "Seleziona chi invitare"
              : `Invita ${selected.size} ${selected.size === 1 ? "persona" : "persone"}`}
          </Button>
          <p aria-live="polite" className="text-sm text-muted-foreground">
            Ognuno riceverà l&apos;email per creare la passkey.
          </p>
        </div>
      )}
      <div aria-live="polite" className="empty:hidden">
        {invite.isSuccess && (
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted-foreground">
            Inviti in partenza: {invite.data.invited}. Ognuno riceve
            l&apos;email per creare la passkey.
            {filter !== "invited" && (
              <Button
                size="sm"
                variant="outline"
                onClick={() => show("invited")}
              >
                Vedi gli invitati
              </Button>
            )}
          </p>
        )}
        {invite.isError && (
          <p role="alert" className="text-sm text-destructive">
            {invite.error.message}
          </p>
        )}
      </div>

      {filter === null || employees.isPending ? (
        <Skeleton className="h-64 w-full" />
      ) : employees.isError ? (
        <p role="alert" className="text-destructive">
          {employees.error.message}
        </p>
      ) : employees.data.items.length === 0 ? (
        <p className="text-muted-foreground">
          {inviting && !deferredSearch
            ? "Nessuno da invitare: tutti gli attivi hanno già un accesso."
            : deferredSearch || filter !== "all"
              ? "Nessun dipendente corrisponde alla ricerca."
              : "Nessun dipendente: compariranno alla prima lettura della fonte."}
        </p>
      ) : (
        <div className="overflow-x-auto rounded-lg border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                {inviting && (
                  <TableHead className="w-10">
                    <input
                      type="checkbox"
                      aria-label="Seleziona tutti in questa pagina"
                      className="size-4 accent-primary"
                      checked={allOnPage}
                      onChange={() => {
                        const next = new Set(selected)
                        for (const id of pageIds) {
                          if (allOnPage) next.delete(id)
                          else next.add(id)
                        }
                        setSelected(next)
                      }}
                    />
                  </TableHead>
                )}
                <TableHead>Codice</TableHead>
                <TableHead>Nome</TableHead>
                <TableHead>Email</TableHead>
                <TableHead>Ruolo</TableHead>
                <TableHead>Stato</TableHead>
                <TableHead>Accesso</TableHead>
                <TableHead>{inviting ? "Arrivato il" : "Dal"}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {employees.data.items.map((e) => (
                <TableRow key={e.id}>
                  {inviting && (
                    <TableCell>
                      <input
                        type="checkbox"
                        aria-label={`Seleziona ${e.first_name} ${e.last_name}`}
                        className="size-4 accent-primary"
                        checked={selected.has(e.employee_id)}
                        disabled={e.role_state !== "set"}
                        onChange={() => toggle(e.employee_id)}
                      />
                    </TableCell>
                  )}
                  <TableCell className="tabular-nums">
                    {e.employee_id}
                  </TableCell>
                  <TableCell className="min-w-40 font-medium whitespace-normal">
                    {e.first_name} {e.last_name}
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {e.email}
                  </TableCell>
                  <TableCell>
                    {e.access === "own" ? (
                      <span className="text-muted-foreground">
                        Tutte le app
                      </span>
                    ) : (
                      <RoleSelect
                        employeeId={e.employee_id}
                        name={`${e.first_name} ${e.last_name}`}
                        roles={e.roles}
                        state={e.role_state}
                      />
                    )}
                  </TableCell>
                  <TableCell>
                    <span className="flex items-center gap-2">
                      <span
                        aria-hidden
                        className={cn(
                          "size-2 rounded-full",
                          e.status === "ACTIVE" ? "bg-line" : "bg-input"
                        )}
                      />
                      {e.status === "ACTIVE" ? "Attivo" : "Non attivo"}
                    </span>
                  </TableCell>
                  <TableCell>
                    {e.status === "ACTIVE" &&
                    e.access === "none" &&
                    e.role_state !== "set" ? (
                      <span className="text-muted-foreground">
                        Prima il ruolo
                      </span>
                    ) : e.status === "ACTIVE" && e.access === "none" ? (
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={invite.isPending}
                        aria-label={`Invita ${e.first_name} ${e.last_name}`}
                        onClick={() => sendInvites([e.employee_id])}
                      >
                        Invita
                      </Button>
                    ) : e.status === "ACTIVE" && e.access === "granted" ? (
                      <span className="flex items-center gap-3">
                        <span className="text-muted-foreground">Invitato</span>
                        <ResendInvite employee={e} />
                      </span>
                    ) : (
                      <span
                        className={cn(
                          e.access === "review"
                            ? "font-medium text-pending-foreground"
                            : "text-muted-foreground"
                        )}
                      >
                        {accessLabel(e)}
                      </span>
                    )}
                  </TableCell>
                  <TableCell className="text-muted-foreground tabular-nums">
                    {date.format(
                      Date.parse(inviting ? e.created_at : e.status_changed_at)
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}

      {inviting && <NotToInvite />}

      {employees.data && pages > 1 && (
        <nav
          aria-label="Pagine"
          className="flex items-center justify-between gap-4 text-sm"
        >
          <span className="text-muted-foreground">
            {employees.data.total} dipendenti · pagina {page} di {pages}
          </span>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={page <= 1}
              onClick={() => setPage(page - 1)}
            >
              Precedente
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={page >= pages}
              onClick={() => setPage(page + 1)}
            >
              Successiva
            </Button>
          </div>
        </nav>
      )}
    </div>
  )
}
