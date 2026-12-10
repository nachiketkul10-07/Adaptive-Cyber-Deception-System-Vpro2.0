import { lazy, Suspense } from "react";
import type { ReactNode } from "react";
import { Route, Routes } from "react-router-dom";
import { RequireAuth, RequireRole, RedirectIfAuthenticated } from "@/app/RouteGuards";
import { RequireMfaPending } from "@/app/RequireMfaPending";
import { AppShell } from "@/layouts/AppShell";
import { LoadingState } from "@/components/ui/States";
import RootRedirect from "@/pages/RootRedirect";

const LoginPage = lazy(() => import("@/pages/auth/LoginPage"));
const MfaPage = lazy(() => import("@/pages/auth/MfaPage"));
const MfaEnrollmentPage = lazy(() => import("@/pages/auth/MfaEnrollmentPage"));
const StepUpPage = lazy(() => import("@/pages/auth/StepUpPage"));
const ChangePasswordPage = lazy(() => import("@/pages/auth/ChangePasswordPage"));
const SessionExpiredPage = lazy(() => import("@/pages/auth/SessionExpiredPage"));
const UnauthorizedPage = lazy(() => import("@/pages/auth/UnauthorizedPage"));
const ForbiddenPage = lazy(() => import("@/pages/auth/ForbiddenPage"));
const NotFoundPage = lazy(() => import("@/pages/auth/NotFoundPage"));
const HelpPage = lazy(() => import("@/pages/HelpPage"));

const UserDashboardPage = lazy(() => import("@/pages/user/DashboardPage"));
const MyFilesPage = lazy(() => import("@/pages/user/MyFilesPage"));
const FileAccessPage = lazy(() => import("@/pages/user/FileAccessPage"));
const MyActivityPage = lazy(() => import("@/pages/user/MyActivityPage"));
const UserSecurityPage = lazy(() => import("@/pages/user/SecurityPage"));

const AnalystDashboardPage = lazy(() => import("@/pages/analyst/DashboardPage"));
const AnalystAccessLogsPage = lazy(() => import("@/pages/analyst/AccessLogsPage"));
const AnalystRiskPage = lazy(() => import("@/pages/analyst/RiskPage"));
const AnalystAlertsPage = lazy(() => import("@/pages/analyst/AlertsPage"));
const AnalystDeceptionPage = lazy(() => import("@/pages/analyst/DeceptionPage"));
const AnalystAnalyticsPage = lazy(() => import("@/pages/analyst/AnalyticsPage"));
const AnalystSecurityPage = lazy(() => import("@/pages/analyst/SecurityPage"));
const SimulatorPage = lazy(() => import("@/pages/shared/SimulatorPage"));

const AdminDashboardPage = lazy(() => import("@/pages/admin/DashboardPage"));
const AdminUsersPage = lazy(() => import("@/pages/admin/UsersPage"));
const AdminFilesPage = lazy(() => import("@/pages/admin/FilesPage"));
const AdminAccessLogsPage = lazy(() => import("@/pages/admin/AccessLogsPage"));
const AdminRiskPage = lazy(() => import("@/pages/admin/RiskPage"));
const AdminAlertsPage = lazy(() => import("@/pages/admin/AlertsPage"));
const AdminDeceptionPage = lazy(() => import("@/pages/admin/DeceptionPage"));
const AuditLogPage = lazy(() => import("@/pages/admin/AuditLogPage"));
const AdminAnalyticsPage = lazy(() => import("@/pages/admin/AnalyticsPage"));
const SettingsPage = lazy(() => import("@/pages/admin/SettingsPage"));
const AdminSecurityPage = lazy(() => import("@/pages/admin/SecurityPage"));

function Page({ children }: { children: ReactNode }) {
  return <Suspense fallback={<LoadingState />}>{children}</Suspense>;
}

export function AppRouter() {
  return (
    <Routes>
      <Route index element={<RootRedirect />} />

      <Route path="/login" element={<Page><RedirectIfAuthenticated><LoginPage /></RedirectIfAuthenticated></Page>} />
      <Route path="/mfa" element={<Page><RequireMfaPending><MfaPage /></RequireMfaPending></Page>} />
      <Route path="/mfa-enroll" element={<Page><RequireMfaPending><MfaEnrollmentPage /></RequireMfaPending></Page>} />
      <Route path="/step-up" element={<Page><RequireAuth><StepUpPage /></RequireAuth></Page>} />
      <Route path="/change-password" element={<Page><RequireAuth><ChangePasswordPage /></RequireAuth></Page>} />
      <Route path="/session-expired" element={<Page><SessionExpiredPage /></Page>} />
      <Route path="/unauthorized" element={<Page><UnauthorizedPage /></Page>} />
      <Route path="/forbidden" element={<Page><ForbiddenPage /></Page>} />

      <Route
        path="/help"
        element={
          <RequireAuth>
            <AppShell />
          </RequireAuth>
        }
      >
        <Route index element={<Page><HelpPage /></Page>} />
      </Route>

      <Route
        path="/user"
        element={
          <RequireAuth>
            <RequireRole roles={["USER"]}>
              <AppShell />
            </RequireRole>
          </RequireAuth>
        }
      >
        <Route index element={<Page><UserDashboardPage /></Page>} />
        <Route path="files" element={<Page><MyFilesPage /></Page>} />
        <Route path="access" element={<Page><FileAccessPage /></Page>} />
        <Route path="activity" element={<Page><MyActivityPage /></Page>} />
        <Route path="security" element={<Page><UserSecurityPage /></Page>} />
      </Route>

      <Route
        path="/analyst"
        element={
          <RequireAuth>
            <RequireRole roles={["ANALYST"]}>
              <AppShell />
            </RequireRole>
          </RequireAuth>
        }
      >
        <Route index element={<Page><AnalystDashboardPage /></Page>} />
        <Route path="access-logs" element={<Page><AnalystAccessLogsPage /></Page>} />
        <Route path="risk" element={<Page><AnalystRiskPage /></Page>} />
        <Route path="alerts" element={<Page><AnalystAlertsPage /></Page>} />
        <Route path="deception" element={<Page><AnalystDeceptionPage /></Page>} />
        <Route path="analytics" element={<Page><AnalystAnalyticsPage /></Page>} />
        <Route path="simulator" element={<Page><SimulatorPage /></Page>} />
        <Route path="security" element={<Page><AnalystSecurityPage /></Page>} />
      </Route>

      <Route
        path="/admin"
        element={
          <RequireAuth>
            <RequireRole roles={["ADMIN"]}>
              <AppShell />
            </RequireRole>
          </RequireAuth>
        }
      >
        <Route index element={<Page><AdminDashboardPage /></Page>} />
        <Route path="users" element={<Page><AdminUsersPage /></Page>} />
        <Route path="files" element={<Page><AdminFilesPage /></Page>} />
        <Route path="access-logs" element={<Page><AdminAccessLogsPage /></Page>} />
        <Route path="risk" element={<Page><AdminRiskPage /></Page>} />
        <Route path="alerts" element={<Page><AdminAlertsPage /></Page>} />
        <Route path="deception" element={<Page><AdminDeceptionPage /></Page>} />
        <Route path="audit" element={<Page><AuditLogPage /></Page>} />
        <Route path="analytics" element={<Page><AdminAnalyticsPage /></Page>} />
        <Route path="simulator" element={<Page><SimulatorPage /></Page>} />
        <Route path="settings" element={<Page><SettingsPage /></Page>} />
        <Route path="security" element={<Page><AdminSecurityPage /></Page>} />
      </Route>

      <Route path="*" element={<Page><NotFoundPage /></Page>} />
    </Routes>
  );
}
