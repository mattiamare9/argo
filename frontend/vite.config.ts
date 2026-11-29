import { resolve } from "node:path"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@": resolve(import.meta.dirname, "./src"),
    },
  },
  build: {
    // I font restano file a parte: la CSP di produzione (font-src 'self') blocca i data: URI.
    assetsInlineLimit: (file) =>
      /\.(woff2?|ttf|otf)$/.test(file) ? false : undefined,
  },
  server: {
    // In sviluppo il backend gira su uvicorn; in produzione Caddy serve frontend e /api insieme.
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
})
