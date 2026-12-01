import { cn } from "@/lib/utils"

/** Il marchio di Argo: il tesserino aziendale col cordino (lo stesso di public/argo.svg). */
export function ArgoLogo({ className }: { className?: string }) {
  return (
    <img
      src="/argo.svg"
      alt=""
      aria-hidden
      className={cn("size-7 shrink-0", className)}
    />
  )
}
