import { buttonVariants } from "@/components/ui/button"

/** Il ritorno da Keycloak non corrisponde a un login di questo browser (pagina rimasta
 * aperta a lungo, due schede, cronologia): spiega e fa ripartire, senza errori tecnici. */
export function LoginFailedPage() {
  return (
    <main className="flex min-h-screen flex-col justify-center gap-6 px-4 py-14 md:px-12">
      <span className="flex items-center gap-2.5 text-lg font-bold tracking-tight">
        <span
          aria-hidden
          className="grid size-7 place-items-center rounded-md bg-primary text-sm text-primary-foreground"
        >
          A
        </span>
        Argo
      </span>
      <div className="flex max-w-[60ch] flex-col gap-3">
        <h1 className="text-4xl font-bold tracking-[-0.03em] text-balance">
          L&apos;accesso non si è completato
        </h1>
        <p className="text-lg text-muted-foreground">
          Succede se la pagina di accesso resta aperta a lungo, o se
          l&apos;accesso parte da un&apos;altra scheda o da un altro browser.
          Riprova: se hai appena usato la passkey, entri subito.
        </p>
      </div>
      <a
        href="/api/auth/login?next=/"
        className={buttonVariants({ size: "lg", className: "w-fit" })}
      >
        Accedi di nuovo
      </a>
    </main>
  )
}
