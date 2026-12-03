import { CheckIcon } from "lucide-react"

import { useBrand, type Brand } from "@/lib/theme"
import { cn } from "@/lib/utils"

const BRANDS: {
  value: Brand
  name: string
  note: string
  swatches: string[]
}[] = [
  {
    value: "safetia",
    name: "Safetia",
    note: "I colori dell'azienda: arancio e grigio del marchio. Predefinito.",
    swatches: ["#F15B29", "#C8421A", "#4C4C4E", "#F4F4F5"],
  },
  {
    value: "argo",
    name: "Argo",
    note: "Il viola di Argo, con il tesserino lilla.",
    swatches: ["#6E52A3", "#A88FE3", "#1D1B26", "#F6F5F9"],
  },
]

/** Preferenze della dashboard per questo browser. Il chiaro/scuro resta nella barra laterale. */
export function SettingsPage() {
  const [brand, setBrand] = useBrand()
  return (
    <div className="flex flex-col gap-8 px-4 py-8 md:px-12 md:py-14">
      <div className="flex flex-col gap-2">
        <h1 className="text-4xl font-bold tracking-[-0.03em]">Impostazioni</h1>
        <p className="max-w-[60ch] text-muted-foreground">
          Valgono per questo browser: chi usa Argo da un altro computer sceglie
          le sue.
        </p>
      </div>

      <section aria-labelledby="colori" className="flex flex-col gap-3">
        <h2 id="colori" className="text-base font-semibold">
          Colori
        </h2>
        <div
          role="radiogroup"
          aria-labelledby="colori"
          className="grid max-w-2xl gap-3 sm:grid-cols-2"
        >
          {BRANDS.map((option) => {
            const selected = brand === option.value
            return (
              <button
                key={option.value}
                type="button"
                role="radio"
                aria-checked={selected}
                onClick={() => setBrand(option.value)}
                className={cn(
                  "flex flex-col gap-3 rounded-lg border bg-card p-4 text-left transition-colors hover:border-primary/60",
                  selected && "border-primary ring-1 ring-primary"
                )}
              >
                <span className="flex items-center justify-between gap-2">
                  <span className="font-semibold">{option.name}</span>
                  {selected && (
                    <CheckIcon aria-hidden className="size-4 text-primary" />
                  )}
                </span>
                <span className="flex gap-1.5" aria-hidden>
                  {option.swatches.map((color) => (
                    <span
                      key={color}
                      className="size-7 rounded-md border border-black/5"
                      style={{ background: color }}
                    />
                  ))}
                </span>
                <span className="text-sm text-muted-foreground">
                  {option.note}
                </span>
              </button>
            )
          })}
        </div>
      </section>
    </div>
  )
}
