import { NavLink } from "react-router-dom";
import { HelpCircle, LogOut, PanelLeftClose, X } from "lucide-react";
import { ADCSBrand } from "@/components/brand/ADCSBrand";
import { CyberText } from "@/components/ui/CyberText";
import { navByRole } from "@/features/navigation/navConfig";
import { useAuth } from "@/app/AuthContext";
import type { AppRole } from "@/types/auth";
import { cn } from "@/lib/cn";

interface SidebarProps {
  role: AppRole;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  desktopOpen?: boolean;
  onToggleDesktop?: () => void;
}

function NavList({ role, onNavigate }: { role: AppRole; onNavigate?: () => void }) {
  const { logout } = useAuth();

  return (
    <div className="flex flex-1 flex-col justify-between overflow-y-auto px-3 py-3">
      <nav className="flex flex-col gap-1.5">
        {navByRole[role].map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            end={item.end}
            onClick={onNavigate}
            className={({ isActive }) =>
              cn(
                "group relative flex items-center gap-3 rounded-[var(--radius-md)] px-3.5 py-2.5 text-sm font-medium transition-all duration-150",
                isActive
                  ? "bg-[color:var(--color-surface-3)] text-[color:var(--color-primary-500)] border border-[color:var(--color-border-accent)] shadow-[var(--shadow-glow-primary)]"
                  : "text-[color:var(--color-text-secondary)] hover:bg-[color:var(--color-surface-2)] hover:text-[color:var(--color-text-primary)]",
              )
            }
          >
            {({ isActive }) => (
              <>
                {isActive && (
                  <span className="absolute left-0 top-1/2 h-5 w-1 -translate-y-1/2 rounded-r-full bg-[color:var(--color-primary-500)]" />
                )}
                <item.icon size={18} className={cn("transition-transform group-hover:scale-110", isActive ? "text-[color:var(--color-primary-400)]" : "text-[color:var(--color-text-muted)]")} />
                <CyberText text={item.label} />
              </>
            )}
          </NavLink>
        ))}
      </nav>

      {/* Bottom Nav Links (Matching Reference Panels 2-7 Footer in Sidebar) */}
      <div className="mt-6 flex flex-col gap-1 border-t border-[color:var(--color-border-subtle)] pt-3">
        <NavLink
          to="/help"
          onClick={onNavigate}
          className="flex items-center gap-3 rounded-[var(--radius-md)] px-3.5 py-2.5 text-sm font-medium text-[color:var(--color-text-muted)] hover:bg-[color:var(--color-surface-2)] hover:text-[color:var(--color-text-primary)] transition-colors"
        >
          <HelpCircle size={18} />
          <span>Help</span>
        </NavLink>
        <button
          onClick={() => {
            if (onNavigate) onNavigate();
            void logout();
          }}
          className="flex w-full items-center gap-3 rounded-[var(--radius-md)] px-3.5 py-2.5 text-left text-sm font-medium text-[color:var(--color-critical-400)] hover:bg-[color:var(--color-surface-2)] transition-colors"
        >
          <LogOut size={18} />
          <span>Logout</span>
        </button>
      </div>
    </div>
  );
}

export function Sidebar({
  role,
  mobileOpen,
  onCloseMobile,
  desktopOpen = true,
  onToggleDesktop,
}: SidebarProps) {
  return (
    <>
      {desktopOpen && (
        <aside className="circuit-motif hidden w-64 shrink-0 flex-col border-r border-[color:var(--color-border-default)] bg-[color:var(--color-bg-raised)] lg:flex">
          <div className="border-b border-[color:var(--color-border-subtle)] px-4 py-5">
            <div className="flex items-start justify-between gap-2">
              <ADCSBrand variant="full" />
              {onToggleDesktop && (
                <button
                  type="button"
                  onClick={onToggleDesktop}
                  aria-label="Close sidebar"
                  title="Collapse sidebar for full-screen view"
                  className="rounded-md p-1.5 text-[color:var(--color-text-muted)] transition-colors hover:bg-[color:var(--color-surface-2)] hover:text-[color:var(--color-text-primary)]"
                >
                  <PanelLeftClose size={18} />
                </button>
              )}
            </div>
            <div className="mt-3 flex items-center gap-2 rounded-md border border-[color:var(--color-border-accent)] bg-[color:var(--color-surface-1)]/80 px-2.5 py-1.5 text-[11px] font-mono text-[color:var(--color-primary-400)]">
              <span className="cyber-pulse-dot h-2 w-2 rounded-full bg-[color:var(--color-primary-500)]" />
              <span>ACTIVE SHIELD · {role}</span>
            </div>
          </div>
          <NavList role={role} />
        </aside>
      )}

      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-black/70 backdrop-blur-sm" onClick={onCloseMobile} aria-hidden />
          <aside className="circuit-motif absolute inset-y-0 left-0 flex w-72 flex-col border-r border-[color:var(--color-border-default)] bg-[color:var(--color-bg-raised)]">
            <div className="flex items-center justify-between border-b border-[color:var(--color-border-subtle)] px-4 py-5">
              <ADCSBrand variant="full" />
              <button onClick={onCloseMobile} aria-label="Close navigation" className="text-[color:var(--color-text-muted)] hover:text-[color:var(--color-text-primary)]">
                <X size={20} />
              </button>
            </div>
            <NavList role={role} onNavigate={onCloseMobile} />
          </aside>
        </div>
      )}
    </>
  );
}
