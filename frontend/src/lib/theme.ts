import { useEffect, useState } from "react"

export type Theme = "light" | "dark"

const KEY = "argo-theme"

function current(): Theme {
  return document.documentElement.classList.contains("dark") ? "dark" : "light"
}

/** Il tema parte da quello del sistema (script in index.html); la scelta fatta qui resta. */
export function useTheme(): [Theme, (theme: Theme) => void] {
  const [theme, setState] = useState<Theme>(current)
  function setTheme(next: Theme) {
    document.documentElement.classList.toggle("dark", next === "dark")
    try {
      localStorage.setItem(KEY, next)
    } catch {
      // Archiviazione bloccata (navigazione privata): il tema vale per questa visita.
    }
    setState(next)
  }
  return [theme, setTheme]
}

export type Brand = "safetia" | "argo"

const BRAND_KEY = "argo-brand"

function currentBrand(): Brand {
  return document.documentElement.dataset.brand === "argo" ? "argo" : "safetia"
}

/** Colori della dashboard: Safetia (predefinito) o Argo (viola). Vale per questo browser. */
export function useBrand(): [Brand, (brand: Brand) => void] {
  const [brand, setState] = useState<Brand>(currentBrand)
  function setBrand(next: Brand) {
    document.documentElement.dataset.brand = next
    document
      .querySelector("link[rel=icon]")
      ?.setAttribute(
        "href",
        next === "argo" ? "/argo.svg" : "/argo-safetia.svg"
      )
    try {
      localStorage.setItem(BRAND_KEY, next)
    } catch {
      // Archiviazione bloccata: la scelta vale per questa visita.
    }
    setState(next)
    window.dispatchEvent(new Event("argo-brand"))
  }
  return [brand, setBrand]
}

/** Per i componenti che mostrano il logo: si aggiornano quando cambia la scelta. */
export function useCurrentBrand(): Brand {
  const [brand, setState] = useState<Brand>(currentBrand)
  useEffect(() => {
    const update = () => setState(currentBrand())
    window.addEventListener("argo-brand", update)
    return () => window.removeEventListener("argo-brand", update)
  }, [])
  return brand
}
