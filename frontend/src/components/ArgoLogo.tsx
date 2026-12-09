import { useCurrentBrand } from "@/lib/theme"
import { cn } from "@/lib/utils"

/** Il marchio di Argo: il tesserino aziendale col cordino, nei colori del tema scelto. */
export function ArgoLogo({ className }: { className?: string }) {
  const brand = useCurrentBrand()
  return (
    <img
      src={brand === "safetia" ? "/argo-safetia.svg" : "/argo.svg"}
      alt=""
      aria-hidden
      className={cn("size-7 shrink-0", className)}
    />
  )
}

/** In testa alle pagine: il marchio dell'azienda, un filo, poi il tesserino di Argo e il nome. */
export function BrandMark() {
  return (
    <span className="flex items-center gap-2.5 text-lg font-bold tracking-tight">
      <img
        src="/safetia.svg"
        alt="SafetIA"
        className="h-[18px] w-auto dark:hidden"
      />
      <img
        src="/safetia-dark.svg"
        alt="SafetIA"
        className="hidden h-[18px] w-auto dark:block"
      />
      <span aria-hidden className="h-6 w-px bg-border" />
      <ArgoLogo className="size-6" />
      Argo
    </span>
  )
}
