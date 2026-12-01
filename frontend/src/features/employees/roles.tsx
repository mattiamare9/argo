import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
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
  const value = state === "unset" ? null : state === "none" ? NONE : roles[0]
  const items = [
    ...(all.data ?? []).map((role) => ({ value: role.slug, label: role.name })),
    { value: NONE, label: "Nessun ruolo" },
  ]
  return (
    <span className="flex flex-col gap-1">
      <Select
        items={items}
        value={value}
        disabled={save.isPending || !all.data}
        onValueChange={(next) => next && save.mutate(next as string)}
      >
        <SelectTrigger
          aria-label={`Ruolo di ${name}`}
          className={cn(
            "w-44 bg-card",
            state === "unset" && "border-pending text-pending-foreground"
          )}
        >
          <SelectValue placeholder="Scegli il ruolo…" />
        </SelectTrigger>
        <SelectContent alignItemWithTrigger={false}>
          {items.map((item) => (
            <SelectItem key={item.value} value={item.value}>
              {item.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {save.isError && (
        <span role="alert" className="text-xs text-destructive">
          {save.error.message}
        </span>
      )}
    </span>
  )
}
