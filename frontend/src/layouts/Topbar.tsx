import { useState } from "react";
import { Bell, ChevronDown, LogOut, Menu, PanelLeftClose, PanelLeftOpen, Play } from "lucide-react";
import { Link } from "react-router-dom";
import { HelpCircle, KeyRound, ShieldCheck, UserCheck } from "lucide-react";
import { useAuth } from "@/app/AuthContext";
import { useAlerts } from "@/features/alerts/useAlerts";
import { roleLabel } from "@/features/navigation/navConfig";
import { ProjectSimulationModal } from "@/features/demo/ProjectSimulationModal";
import { ThemeToggleButton } from "@/features/theme/ThemeToggleButton";
import type { AuthenticatedIdentity } from "@/types/auth";

function AlertsIndicator({ to }: { to: string }) {
  const { data } = useAlerts();
  const openCount = data?.alerts.filter((a) => a.status === "OPEN").length ?? 0;
  return (
    <Link to={to} className="relative p-2 rounded-[var(--radius-md)] hover:bg-[color:var(--color-surface-2)] transition-colors" title="Alerts" aria-label="Alerts">
      <Bell size={18} className="text-[color:var(--color-text-secondary)]" />
      {openCount > 0 && (
        <span className="absolute top-1 right-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-[color:var(--color-critical-500)] px-1 text-[10px] font-bold text-[#1a0505] shadow-[var(--shadow-glow-critical)]">
          {openCount}
        </span>
      )}
    </Link>
  );
}

function ProfileMenu({ user }: { user: AuthenticatedIdentity }) {
  const [open, setOpen] = useState(false);
  const { logout } = useAuth();
  const initials = user.username.slice(0, 2).toUpperCase();
  const securityPath = `/${user.role.toLowerCase()}/security`;

  return (
    <div className="relative">
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-2.5 rounded-[var(--radius-md)] border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] px-2.5 py-1.5 hover:border-[color:var(--color-border-accent)] hover:bg-[color:var(--color-surface-2)]"
        aria-expanded={open}
        aria-haspopup="menu"
      >
        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-gradient-to-br from-[color:var(--color-primary-500)]/20 to-[color:var(--color-surface-3)] text-xs font-bold text-[color:var(--color-primary-400)] border border-[color:var(--color-primary-500)]/40">
          {initials}
        </span>
        <span className="hidden text-left sm:block">
          <span className="block text-xs font-semibold text-[color:var(--color-text-primary)]">{user.username}</span>
          <span className="block text-[10px] text-[color:var(--color-text-muted)] font-mono">{roleLabel[user.role]}</span>
        </span>
        <ChevronDown size={14} className="text-[color:var(--color-text-muted)]" />
      </button>

      {open && (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} />
          <div
            role="menu"
            className="absolute right-0 z-50 mt-2 w-56 rounded-xl border border-[color:var(--color-border-default)] bg-[color:var(--color-surface-2)] p-1.5 shadow-2xl backdrop-blur-md"
          >
            <div className="border-b border-[color:var(--color-border-subtle)] px-3 py-2 mb-1">
              <p className="text-xs font-bold text-[color:var(--color-text-primary)]">{user.username}</p>
              <p className="text-[10px] text-[color:var(--color-text-muted)]">{roleLabel[user.role]} Account</p>
            </div>
            <div className="flex flex-col gap-0.5 text-xs text-[color:var(--color-text-secondary)]">
              {user.role === "ADMIN" && <Link to="/step-up" onClick={() => setOpen(false)} className="flex items-center gap-2 rounded-lg px-3 py-1.5 hover:bg-[color:var(--color-surface-3)] hover:text-[color:var(--color-text-primary)]">
                <KeyRound size={14} className="text-[color:var(--color-primary-500)]" /> Re-authenticate for admin changes
              </Link>}
              {user.role === "USER" && <Link to="/user/activity" onClick={() => setOpen(false)} className="flex items-center gap-2 rounded-lg px-3 py-1.5 hover:bg-[color:var(--color-surface-3)] hover:text-[color:var(--color-text-primary)]">
                <UserCheck size={14} className="text-[color:var(--color-primary-500)]" /> My Activity
              </Link>}
              <Link to={securityPath} onClick={() => setOpen(false)} className="flex items-center gap-2 rounded-lg px-3 py-1.5 hover:bg-[color:var(--color-surface-3)] hover:text-[color:var(--color-text-primary)]">
                <ShieldCheck size={14} className="text-[color:var(--color-primary-500)]" /> Account security
              </Link>
              <Link to="/help" onClick={() => setOpen(false)} className="flex items-center gap-2 rounded-lg px-3 py-1.5 hover:bg-[color:var(--color-surface-3)] hover:text-[color:var(--color-text-primary)]">
                <HelpCircle size={14} className="text-[color:var(--color-text-muted)]" /> Help & Support
              </Link>
            </div>
            <div className="my-1 border-t border-[color:var(--color-border-subtle)]" />
            <button
              role="menuitem"
              onClick={() => {
                setOpen(false);
                void logout();
              }}
              className="flex w-full items-center gap-2 rounded-lg px-3 py-1.5 text-left text-xs font-semibold text-[color:var(--color-critical-400)] hover:bg-[color:var(--color-critical-500)]/10"
            >
              <LogOut size={14} /> Logout
            </button>
          </div>
        </>
      )}
    </div>
  );
}

export function Topbar({
  user,
  onOpenMobileNav,
  desktopSidebarOpen = true,
  onToggleDesktopSidebar,
}: {
  user: AuthenticatedIdentity;
  onOpenMobileNav: () => void;
  desktopSidebarOpen?: boolean;
  onToggleDesktopSidebar?: () => void;
}) {
  const [demoOpen, setDemoOpen] = useState(false);
  const alertsPath = user.role === "ADMIN" ? "/admin/alerts" : "/analyst/alerts";
  return (
    <header className="relative z-30 flex h-16 shrink-0 items-center justify-between border-b border-[color:var(--color-border-default)] bg-[color:var(--color-bg-raised)]/90 px-4 sm:px-6 backdrop-blur-md">
      <div className="flex items-center gap-3 flex-1 max-w-md">
        <button onClick={onOpenMobileNav} aria-label="Open navigation" className="text-[color:var(--color-text-secondary)] hover:text-[color:var(--color-text-primary)] lg:hidden">
          <Menu size={20} />
        </button>
        {onToggleDesktopSidebar && (
          <button
            type="button"
            onClick={onToggleDesktopSidebar}
            aria-label={desktopSidebarOpen ? "Close sidebar" : "Open sidebar"}
            title={desktopSidebarOpen ? "Collapse sidebar for full-screen view" : "Open sidebar navigation"}
            className="hidden items-center gap-1.5 rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] px-2.5 py-1.5 text-xs font-medium text-[color:var(--color-text-secondary)] transition-colors hover:border-[color:var(--color-border-accent)] hover:bg-[color:var(--color-surface-2)] hover:text-[color:var(--color-text-primary)] lg:inline-flex"
          >
            {desktopSidebarOpen ? <PanelLeftClose size={16} /> : <PanelLeftOpen size={16} />}
            <span>{desktopSidebarOpen ? "Hide Menu" : "Show Menu"}</span>
          </button>
        )}
      </div>

      <div className="ml-auto flex items-center gap-3">
        <button
          type="button"
          onClick={() => setDemoOpen(true)}
          className="flex items-center gap-1.5 rounded-lg border border-[color:var(--color-primary-500)]/40 bg-[color:var(--color-primary-500)]/10 px-3 py-1.5 text-xs font-semibold text-[color:var(--color-primary-400)] hover:bg-[color:var(--color-primary-500)]/20 transition-all shadow-[var(--shadow-glow-primary)]"
          title="Run end-to-end ADCS & Sandbox simulation"
        >
          <Play size={14} />
          <span>Run Simulation</span>
        </button>
        {(user.role === "ANALYST" || user.role === "ADMIN") && <AlertsIndicator to={alertsPath} />}
        <ThemeToggleButton />
        <ProfileMenu user={user} />
      </div>

      {demoOpen && <ProjectSimulationModal open={demoOpen} onClose={() => setDemoOpen(false)} />}
    </header>
  );
}
