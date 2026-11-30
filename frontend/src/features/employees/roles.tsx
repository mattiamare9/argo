import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { apiGet, apiPost } from "@/lib/api"
import { cn } from "@/lib/utils"

export type Role = { slug: string; name: string }
export type RoleState = "unset" | "none" | "set"

const NONE = "__none"

export function useRoles() {
  return useQuery({
    queryKey: ["roles"],
    queryFn: () => apiGet<Role[]>("/api/roles"),
    staleTime: Infinity,
  })
}

/** Un ruolo per persona dalla dashboard (il backend ne accetta più di uno). */
export function RoleSelect({
  employeeId,
  name,
  roles,
  state,
}: {
  employeeId: string
  name: string
  roles: string[]
  state: RoleState
}) {
  const client = useQueryClient()
  const all = useRoles()
  const save = useMutation({
    mutationFn: (value: string) =>
      apiPost(
        `/api/employees/${encodeURIComponent(employeeId)}/roles`,
        { roles: value === NONE ? [] : [value] },
        "PUT"
      ),
    onSettled: () => client.invalidateQueries({ queryKey: ["employees"] }),
  })
  const value = state === "unset" ? "" : state === "none" ? NONE : roles[0]
  return (
    <span className="flex flex-col gap-1">
      <select
        aria-label={`Ruolo di ${name}`}
        value={value}
        disabled={save.isPending || !all.data}
        onChange={(event) => save.mutate(event.target.value)}
        className={cn(
          "h-8 max-w-48 rounded-lg border border-input bg-card px-2 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 disabled:opacity-50",
          state === "unset" && "border-pending text-pending-foreground"
        )}
      >
        {state === "unset" && (
          <option value="" disabled>
            Scegli il ruolo…
          </option>
        )}
        {(all.data ?? []).map((role) => (
          <option key={role.slug} value={role.slug}>
            {role.name}
          </option>
        ))}
        <option value={NONE}>Nessun ruolo</option>
      </select>
      {save.isError && (
        <span role="alert" className="text-xs text-destructive">
          {save.error.message}
        </span>
      )}
    </span>
  )
}
