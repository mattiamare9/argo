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

/** In testa alla barra: il tesserino di Argo (nei colori del tema) e il nome. */
export function BrandMark() {
  return (
    <span className="flex items-center gap-2.5 text-lg font-bold tracking-tight">
      <ArgoLogo />
      Argo
    </span>
  )
}
