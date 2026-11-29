import { useState } from "react"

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
