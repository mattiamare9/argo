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

/** In testa alla barra: col tema Safetia il logo dell'azienda sopra il nome di Argo. */
export function BrandMark() {
  const brand = useCurrentBrand()
  if (brand === "argo")
    return (
      <span className="flex items-center gap-2.5 text-lg font-bold tracking-tight">
        <ArgoLogo />
        Argo
      </span>
    )
  return (
    <span className="flex flex-col gap-2">
      {/* In scuro le lettere grigie diventano chiare: stesso logo, leggibile sul fondo scuro. */}
      <img
        src="/safetia.svg"
        alt="SafetIA"
        className="hidden w-36 md:block dark:md:hidden"
      />
      <img
        src="/safetia-dark.svg"
        alt="SafetIA"
        className="hidden w-36 dark:md:block"
      />
      <span className="flex items-center gap-2 text-lg font-bold tracking-tight">
        <ArgoLogo className="size-6" />
        Argo
      </span>
    </span>
  )
}
