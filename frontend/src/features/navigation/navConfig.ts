import type { LucideIcon } from "lucide-react";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  FileLock2,
  FileSearch,
  Fingerprint,
  Gauge,
  LayoutDashboard,
  PlayCircle,
  ScrollText,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Users,
} from "lucide-react";
import type { AppRole } from "@/types/auth";

export interface NavItem {
  label: string;
  path: string;
  icon: LucideIcon;
  end?: boolean;
}

export const navByRole: Record<AppRole, NavItem[]> = {
  USER: [
    { label: "Dashboard", path: "/user", icon: LayoutDashboard, end: true },
    { label: "My Files", path: "/user/files", icon: FileLock2 },
    { label: "File Access", path: "/user/access", icon: Fingerprint },
    { label: "My Activity", path: "/user/activity", icon: Activity },
    { label: "Security", path: "/user/security", icon: ShieldCheck },
  ],
  ANALYST: [
    { label: "Dashboard", path: "/analyst", icon: LayoutDashboard, end: true },
    { label: "Access Logs", path: "/analyst/access-logs", icon: ScrollText },
    { label: "Risk Monitoring", path: "/analyst/risk", icon: Gauge },
    { label: "Alerts", path: "/analyst/alerts", icon: AlertTriangle },
    { label: "Deception / Trace", path: "/analyst/deception", icon: FileSearch },
    { label: "Analytics", path: "/analyst/analytics", icon: BarChart3 },
    { label: "Live Simulator", path: "/analyst/simulator", icon: PlayCircle },
    { label: "Security", path: "/analyst/security", icon: ShieldCheck },
  ],
  ADMIN: [
    { label: "Dashboard", path: "/admin", icon: LayoutDashboard, end: true },
    { label: "Users", path: "/admin/users", icon: Users },
    { label: "Protected Files", path: "/admin/files", icon: FileLock2 },
    { label: "Access Logs", path: "/admin/access-logs", icon: ScrollText },
    { label: "Risk Monitoring", path: "/admin/risk", icon: Gauge },
    { label: "Alerts", path: "/admin/alerts", icon: AlertTriangle },
    { label: "Deception / Trace", path: "/admin/deception", icon: FileSearch },
    { label: "Audit Log", path: "/admin/audit", icon: ShieldAlert },
    { label: "Analytics", path: "/admin/analytics", icon: BarChart3 },
    { label: "Live Simulator", path: "/admin/simulator", icon: PlayCircle },
    { label: "Settings", path: "/admin/settings", icon: Settings },
    { label: "Security", path: "/admin/security", icon: ShieldCheck },
  ],
};

export const roleLabel: Record<AppRole, string> = {
  USER: "Employee",
  ANALYST: "Security Analyst",
  ADMIN: "Administrator",
};
