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

  if (session.status !== "authenticated") return null;
  const { user } = session;

  return (
    <div className="flex min-h-svh bg-[color:var(--color-bg-base)]">
      <CyberCursorReticle />
      <Sidebar role={user.role} mobileOpen={mobileNavOpen} onCloseMobile={() => setMobileNavOpen(false)} />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar user={user} onOpenMobileNav={() => setMobileNavOpen(true)} />
        <main className="circuit-motif flex-1 overflow-y-auto p-4 sm:p-6">
          <div key={location.pathname} className="cyber-page-enter mx-auto max-w-7xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
