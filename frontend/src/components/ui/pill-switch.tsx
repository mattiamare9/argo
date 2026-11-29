import { cn } from "@/lib/utils"

type Option<T extends string> = {
  value: T
  label: React.ReactNode
  /** Nome per gli screen reader quando l'etichetta è un'icona o un codice. */
  name: string
}

/** Scelta tra poche opzioni a pillola: una vaschetta con la pastiglia dell'opzione attiva
 * sollevata. Stessa forma della pillola lingua della pagina di login. */
export function PillSwitch<T extends string>({
  label,
  value,
  options,
  onChange,
  className,
}: {
  label: string
  value: T
  options: Option<T>[]
  onChange: (value: T) => void
  className?: string
}) {
  return (
    <div
      role="radiogroup"
      aria-label={label}
      className={cn(
        "inline-flex w-fit gap-0.5 rounded-full bg-muted p-[3px]",
        className
      )}
    >
      {options.map((option) => {
        const active = option.value === value
        return (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={active}
            aria-label={option.name}
            title={option.name}
            onClick={() => onChange(option.value)}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full px-3 py-[5px] text-xs font-semibold tracking-[0.04em] text-muted-foreground transition-[color,background-color,box-shadow] duration-150 ease-out hover:text-foreground [&_svg]:size-3.5",
              active &&
                "bg-card text-primary shadow-(--pill-lift) hover:text-primary"
            )}
          >
            {option.label}
          </button>
        )
      })}
    </div>
  )
}
