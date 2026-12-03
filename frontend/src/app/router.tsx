import { createBrowserRouter } from "react-router"

import { AppLayout } from "@/components/layout/AppLayout"
import { ApplicationsPage } from "@/features/applications/ApplicationsPage"
import { AuditPage } from "@/features/audit/AuditPage"
import { LoginFailedPage } from "@/features/auth/LoginFailedPage"
import { RequireAuth } from "@/features/auth/RequireAuth"
import { DashboardPage } from "@/features/dashboard/DashboardPage"
import { EmployeesPage } from "@/features/employees/EmployeesPage"
import { KeysPage } from "@/features/keys/KeysPage"
import { OperationsPage } from "@/features/provisioning/OperationsPage"
import { SyncPage } from "@/features/synchronization/SyncPage"
import { SettingsPage } from "@/features/settings/SettingsPage"

export const router = createBrowserRouter([
  { path: "accesso-non-riuscito", element: <LoginFailedPage /> },
  {
    element: (
      <RequireAuth>
        <AppLayout />
      </RequireAuth>
    ),
    children: [
      { index: true, element: <DashboardPage /> },
      { path: "dipendenti", element: <EmployeesPage /> },
      { path: "sincronizzazione", element: <SyncPage /> },
      { path: "operazioni", element: <OperationsPage /> },
      { path: "applicazioni", element: <ApplicationsPage /> },
      { path: "chiavi", element: <KeysPage /> },
      { path: "impostazioni", element: <SettingsPage /> },
      { path: "registro", element: <AuditPage /> },
    ],
  },
])
