import { useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { useAuth } from "@/app/AuthContext";
import { Sidebar } from "@/layouts/Sidebar";
import { Topbar } from "@/layouts/Topbar";
import { CyberCursorReticle } from "@/components/ui/CyberCursorReticle";

export function AppShell() {
  const { session } = useAuth();
  const location = useLocation();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [desktopSidebarOpen, setDesktopSidebarOpen] = useState(() => {
    try {
      return window.localStorage.getItem("adcs_sidebar_open") !== "false";
    } catch {
      return true;
    }
  });

  function toggleDesktopSidebar() {
    setDesktopSidebarOpen((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem("adcs_sidebar_open", String(next));
      } catch {
        // ignore storage errors
      }
      return next;
    });
  }

  if (session.status !== "authenticated") return null;
  const { user } = session;

  return (
    <div className="flex min-h-svh bg-[color:var(--color-bg-base)]">
      <CyberCursorReticle />
      <Sidebar
        role={user.role}
        mobileOpen={mobileNavOpen}
        onCloseMobile={() => setMobileNavOpen(false)}
        desktopOpen={desktopSidebarOpen}
        onToggleDesktop={toggleDesktopSidebar}
      />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar
          user={user}
          onOpenMobileNav={() => setMobileNavOpen(true)}
          desktopSidebarOpen={desktopSidebarOpen}
          onToggleDesktopSidebar={toggleDesktopSidebar}
        />
        <main className="circuit-motif flex-1 overflow-y-auto p-4 sm:p-6">
          <div
            key={location.pathname}
            className={
              desktopSidebarOpen
                ? "cyber-page-enter mx-auto max-w-7xl transition-all duration-200"
                : "cyber-page-enter mx-auto w-full max-w-none transition-all duration-200"
            }
          >
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
