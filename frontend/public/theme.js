// Tema prima del primo disegno: niente lampo bianco aprendo la dashboard al buio.
// File esterno e non inline: la CSP di produzione accetta solo script dello stesso dominio.
try {
  const saved = localStorage.getItem("argo-theme")
  const dark = saved
    ? saved === "dark"
    : matchMedia("(prefers-color-scheme: dark)").matches
  document.documentElement.classList.toggle("dark", dark)
  // Colori: Safetia (predefinito) o Argo (viola), scelti in Impostazioni.
  document.documentElement.dataset.brand =
    localStorage.getItem("argo-brand") === "argo" ? "argo" : "safetia"
  // icona della scheda del browser nei colori scelti (in index.html c'è quella Safetia)
  if (document.documentElement.dataset.brand === "argo")
    document.querySelector("link[rel=icon]").href = "/argo.svg"
} catch {
  // Archiviazione bloccata: tema chiaro con i colori Safetia.
  document.documentElement.dataset.brand = "safetia"
}
