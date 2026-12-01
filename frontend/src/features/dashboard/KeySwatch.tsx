export type KeyState = "hung" | "returned" | "pending"

/**
 * Il tesserino di un accesso: pieno (attivo), tratteggiato (nessun accesso) o in ambra
 * (operazione non completata). Lo stesso segno del logo di Argo, in piccolo.
 */
export function KeySwatch({ state }: { state: KeyState }) {
  return (
    <svg
      aria-hidden
      viewBox="0 0 14 20"
      className="h-5 w-3.5 shrink-0 overflow-visible"
    >
      {state === "hung" && (
        <>
          <rect
            x="1"
            y="3"
            width="12"
            height="16"
            rx="2"
            className="fill-line"
          />
          <rect x="5" y="1" width="4" height="4" rx="1" className="fill-line" />
          <rect
            x="5"
            y="5.5"
            width="4"
            height="1.2"
            rx="0.6"
            className="fill-card"
          />
          <circle cx="7" cy="10.5" r="2" className="fill-card" />
          <path d="M3.8 16.5a3.2 3.2 0 0 1 6.4 0z" className="fill-card" />
        </>
      )}
      {state === "returned" && (
        <rect
          x="1.5"
          y="3.5"
          width="11"
          height="15"
          rx="2"
          strokeWidth="1.5"
          strokeDasharray="2.5 2"
          className="fill-none stroke-muted-foreground"
        />
      )}
      {state === "pending" && (
        <>
          <rect
            x="1.5"
            y="3.5"
            width="11"
            height="15"
            rx="2"
            strokeWidth="1.5"
            className="fill-pending-soft stroke-pending"
          />
          <rect
            x="5"
            y="1"
            width="4"
            height="4"
            rx="1"
            className="fill-pending"
          />
          <circle
            cx="7"
            cy="10.5"
            r="2"
            strokeWidth="1.3"
            className="fill-none stroke-pending"
          />
        </>
      )}
    </svg>
  )
}
