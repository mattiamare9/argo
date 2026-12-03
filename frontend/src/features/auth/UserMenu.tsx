import { LogOutIcon, MoonIcon, SettingsIcon, SunIcon } from "lucide-react"
import { NavLink } from "react-router"

import { Button, buttonVariants } from "@/components/ui/button"
import { PillSwitch } from "@/components/ui/pill-switch"
import { useLogout, useMe, type Role } from "@/features/auth/api"
import { useTheme } from "@/lib/theme"

const ROLE_LABEL: Record<Role, string> = {
  "iam-admin": "Amministratore",
  "iam-owner": "Titolare",
}

export function UserMenu() {
  const me = useMe()
  const logout = useLogout()
  const [theme, setTheme] = useTheme()
  if (!me.data) return null

  return (
    <div className="flex items-center gap-3 md:mt-auto md:flex-col md:items-stretch md:gap-2 md:border-t md:pt-4">
      <div className="hidden min-w-0 flex-col md:flex">
        <span className="truncate text-sm font-semibold">
          {me.data.display_name}
        </span>
        <span className="truncate text-[13px] text-muted-foreground">
          {me.data.roles.map((role) => ROLE_LABEL[role]).join(" · ")}
        </span>
      </div>
      <PillSwitch
        label="Tema"
        value={theme}
        onChange={setTheme}
        options={[
          {
            value: "light",
            name: "Tema chiaro",
            label: (
              <>
                <SunIcon aria-hidden />
                Chiaro
              </>
            ),
          },
          {
            value: "dark",
            name: "Tema scuro",
            label: (
              <>
                <MoonIcon aria-hidden />
                Scuro
              </>
            ),
          },
        ]}
      />
      <div className="flex items-center gap-1 md:justify-between">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => logout.mutate()}
          disabled={logout.isPending}
        >
          <LogOutIcon data-icon="inline-start" />
          Esci
        </Button>
        <NavLink
          to="/impostazioni"
          aria-label="Impostazioni"
          title="Impostazioni"
          className={({ isActive }) =>
            buttonVariants({
              variant: isActive ? "secondary" : "ghost",
              size: "icon-sm",
            })
          }
        >
          <SettingsIcon aria-hidden />
        </NavLink>
      </div>
    </div>
  )
}
