// Tema prima del primo disegno: niente lampo bianco aprendo la dashboard al buio.
// File esterno e non inline: la CSP di produzione accetta solo script dello stesso dominio.
try {
  const saved = localStorage.getItem("argo-theme")
  const dark = saved
    ? saved === "dark"
    : matchMedia("(prefers-color-scheme: dark)").matches
  document.documentElement.classList.toggle("dark", dark)
} catch {
  // Archiviazione bloccata: resta il tema chiaro.
}
