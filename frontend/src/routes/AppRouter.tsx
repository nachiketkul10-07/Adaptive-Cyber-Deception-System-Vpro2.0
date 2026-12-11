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
import HelpPage from "@/pages/HelpPage";

import UserDashboardPage from "@/pages/user/DashboardPage";
import MyFilesPage from "@/pages/user/MyFilesPage";
import FileAccessPage from "@/pages/user/FileAccessPage";
import MyActivityPage from "@/pages/user/MyActivityPage";
import UserSecurityPage from "@/pages/user/SecurityPage";

import AnalystDashboardPage from "@/pages/analyst/DashboardPage";
import AnalystAccessLogsPage from "@/pages/analyst/AccessLogsPage";
import AnalystRiskPage from "@/pages/analyst/RiskPage";
import AnalystAlertsPage from "@/pages/analyst/AlertsPage";
import AnalystDeceptionPage from "@/pages/analyst/DeceptionPage";
import AnalystAnalyticsPage from "@/pages/analyst/AnalyticsPage";
import AnalystSecurityPage from "@/pages/analyst/SecurityPage";
import SimulatorPage from "@/pages/shared/SimulatorPage";

import AdminDashboardPage from "@/pages/admin/DashboardPage";
import AdminUsersPage from "@/pages/admin/UsersPage";
import AdminFilesPage from "@/pages/admin/FilesPage";
import AdminAccessLogsPage from "@/pages/admin/AccessLogsPage";
import AdminRiskPage from "@/pages/admin/RiskPage";
import AdminAlertsPage from "@/pages/admin/AlertsPage";
import AdminDeceptionPage from "@/pages/admin/DeceptionPage";
import AuditLogPage from "@/pages/admin/AuditLogPage";
import AdminAnalyticsPage from "@/pages/admin/AnalyticsPage";
import SettingsPage from "@/pages/admin/SettingsPage";
import AdminSecurityPage from "@/pages/admin/SecurityPage";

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
