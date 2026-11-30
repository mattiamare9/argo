import { ChevronRightIcon } from "lucide-react"

import { KeySwatch, type KeyState } from "@/features/dashboard/KeySwatch"
import type { Plate } from "@/features/dashboard/api"
import { cn } from "@/lib/utils"

const LEGEND: { state: KeyState; label: string }[] = [
  { state: "hung", label: "Chiave appesa: accesso attivo" },
  { state: "returned", label: "Gancio vuoto: nessun accesso" },
  { state: "pending", label: "Chiave in ambra: operazione non completata" },
]

const KEY_STATE_LABEL: Record<KeyState, string> = {
  hung: "attivo",
  returned: "nessun accesso",
  pending: "operazione non completata",
}

/** La legenda delle chiavi, accanto al titolo del quadro. */
export function KeyLegend() {
  return (
    <ul
      aria-label="Legenda"
      className="flex flex-wrap gap-x-6 gap-y-2 text-sm text-muted-foreground"
    >
      {LEGEND.map((item) => (
        <li key={item.state} className="flex items-center gap-2">
          <KeySwatch state={item.state} />
          {item.label}
        </li>
      ))}
    </ul>
  )
}

/** Il quadro accessi: in vista chi ha almeno una chiave, gli altri raccolti in una tendina. */
export function KeyBoard({ plates }: { plates: Plate[] }) {
  const withAccess = plates.filter((p) =>
    p.keys.some((k) => k.state !== "returned")
  )
  const without = plates.filter((p) => !withAccess.includes(p))
  return (
    <div className="flex flex-col gap-6 rounded-xl bg-muted p-4 shadow-(--board-recess) md:p-8">
      {plates.length === 0 ? (
        <div className="flex max-w-[60ch] flex-col gap-1.5">
          <p className="font-semibold">Il quadro è ancora vuoto</p>
          <p className="text-muted-foreground">
            Ogni dipendente comparirà qui con le chiavi delle applicazioni a cui
            ha accesso, alla prima lettura del file dei dipendenti.
          </p>
        </div>
      ) : (
        <>
          {withAccess.length > 0 ? (
            <Plates plates={withAccess} />
          ) : (
            <p className="text-muted-foreground">
              Ancora nessuno ha un accesso: invita i dipendenti dalla pagina
              Dipendenti.
            </p>
          )}
          {without.length > 0 && (
            <details className="group">
              <summary className="flex w-fit cursor-pointer list-none items-center gap-2 rounded-md text-sm font-medium text-muted-foreground hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring [&::-webkit-details-marker]:hidden">
                <ChevronRightIcon
                  aria-hidden
                  className="size-4 transition-transform group-open:rotate-90"
                />
                Senza accessi: {without.length}{" "}
                {without.length === 1 ? "persona" : "persone"}
              </summary>
              <div className="mt-4">
                <Plates plates={without} />
              </div>
            </details>
          )}
        </>
      )}
    </div>
  )
}

function Plates({ plates }: { plates: Plate[] }) {
  return (
    <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6">
      {plates.map((plate) => (
        <li
          key={plate.employee_id}
          className={cn(
            "flex flex-col gap-3 rounded-lg border bg-card p-3",
            plate.keys.some((k) => k.state === "pending") && "border-pending"
          )}
        >
          <div className="flex items-baseline justify-between gap-2 text-xs text-muted-foreground">
            <data value={plate.employee_id}>{plate.employee_id}</data>
            {plate.status === "INACTIVE" && <span>non attivo</span>}
          </div>
          <span
            className={cn(
              "truncate text-sm font-semibold",
              plate.status === "INACTIVE" && "text-muted-foreground"
            )}
          >
            {plate.first_name} {plate.last_name}
          </span>
          <ul className="flex gap-1.5" aria-label="Accessi">
            {plate.keys.map((key) => (
              <li
                key={key.name}
                title={`${key.name}: ${KEY_STATE_LABEL[key.state]}`}
              >
                <KeySwatch state={key.state} />
                <span className="sr-only">
                  {key.name}: {KEY_STATE_LABEL[key.state]}
                </span>
              </li>
            ))}
          </ul>
        </li>
      ))}
    </ul>
  )
}
