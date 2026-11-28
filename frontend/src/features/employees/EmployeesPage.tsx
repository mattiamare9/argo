import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query"
import { SearchIcon } from "lucide-react"
import { useDeferredValue, useState } from "react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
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
  access: "none" | "granted" | "review"
  name_review_from: string | null
}

type EmployeePage = {
  items: Employee[]
  total: number
  page: number
  page_size: number
}

// "Da invitare": attivi senza accesso, dagli ultimi arrivati (chi è appena comparso nella fonte).
type Filter = "all" | "invite" | "INACTIVE"

const PAGE_SIZE = 25
const date = new Intl.DateTimeFormat("it-IT", { dateStyle: "medium" })

function useEmployees(search: string, filter: Filter, page: number) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(PAGE_SIZE),
  })
  if (search) params.set("search", search)
  if (filter === "INACTIVE") params.set("status", "INACTIVE")
  if (filter === "invite") {
    params.set("status", "ACTIVE")
    params.set("access", "none")
    params.set("sort", "newest")
  }
  return useQuery({
    queryKey: ["employees", search, filter, page],
    queryFn: () => apiGet<EmployeePage>(`/api/employees?${params}`),
    placeholderData: keepPreviousData,
  })
}

function accessLabel(e: Employee): string {
  if (e.status === "INACTIVE") return "—"
  if (e.access === "review") return "Sospeso: verifica il nome"
  return e.access === "granted" ? "Invitato" : "Da invitare"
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

export function EmployeesPage() {
  const client = useQueryClient()
  const [search, setSearch] = useState("")
  const [filter, setFilter] = useState<Filter>("all")
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const deferredSearch = useDeferredValue(search.trim())
  const employees = useEmployees(deferredSearch, filter, page)
  const pages = employees.data
    ? Math.max(1, Math.ceil(employees.data.total / PAGE_SIZE))
    : 1
  const inviting = filter === "invite"
  const pageIds = employees.data?.items.map((e) => e.employee_id) ?? []
  const allOnPage =
    pageIds.length > 0 && pageIds.every((id) => selected.has(id))
  const invite = useMutation({
    mutationFn: (ids: string[]) =>
      apiPost<{ invited: number }>("/api/provisioning/invitations", {
        employee_ids: ids,
      }),
    onSuccess: () => setSelected(new Set()),
    onSettled: () => client.invalidateQueries({ queryKey: ["employees"] }),
  })

  function toggle(id: string) {
    const next = new Set(selected)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setSelected(next)
  }

  return (
    <div className="flex flex-col gap-6 px-4 py-8 md:px-12 md:py-14">
      <div className="flex flex-col gap-2">
        <h1 className="text-4xl font-bold tracking-[-0.03em]">Dipendenti</h1>
        <p className="max-w-[60ch] text-muted-foreground">
          Come risultano dalla fonte dei dipendenti: si modificano solo lì. Argo
          non dà accessi da solo: l&apos;account e l&apos;email per la passkey
          partono quando inviti qualcuno.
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
          aria-label="Filtra per stato"
          variant="outline"
          value={[filter]}
          onValueChange={(value) => {
            if (value[0]) setFilter(value[0] as Filter)
            setPage(1)
            setSelected(new Set())
          }}
        >
          <ToggleGroupItem value="all">Tutti</ToggleGroupItem>
          <ToggleGroupItem value="invite">Da invitare</ToggleGroupItem>
          <ToggleGroupItem value="INACTIVE">Non attivi</ToggleGroupItem>
        </ToggleGroup>
      </div>

      {inviting && (
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:gap-4">
          <Button
            disabled={selected.size === 0 || invite.isPending}
            onClick={() => invite.mutate([...selected])}
          >
            {selected.size === 0
              ? "Seleziona chi invitare"
              : `Invita ${selected.size} ${selected.size === 1 ? "persona" : "persone"}`}
          </Button>
          <p aria-live="polite" className="text-sm text-muted-foreground">
            {invite.isSuccess
              ? `Inviti in partenza: ${invite.data.invited}. Ognuno riceve l'email per creare la passkey.`
              : "Dagli ultimi arrivati. Ognuno riceverà l'email per creare la passkey."}
          </p>
          {invite.isError && (
            <p role="alert" className="text-sm text-destructive">
              {invite.error.message}
            </p>
          )}
        </div>
      )}

      {employees.isPending ? (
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
                        onChange={() => toggle(e.employee_id)}
                      />
                    </TableCell>
                  )}
                  <TableCell className="tabular-nums">
                    {e.employee_id}
                  </TableCell>
                  <TableCell className="font-medium">
                    {e.first_name} {e.last_name}
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {e.email}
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
                  <TableCell
                    className={cn(
                      e.access === "review"
                        ? "font-medium text-pending-foreground"
                        : "text-muted-foreground"
                    )}
                  >
                    {accessLabel(e)}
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
