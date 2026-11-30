import { useMemo } from "react";
import { Link } from "react-router-dom";
import { Activity, CheckCircle2, Clock, FileLock2, Fingerprint, HelpCircle, ScrollText, ShieldCheck } from "lucide-react";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { MetricCard } from "@/components/ui/MetricCard";
import { Button } from "@/components/ui/Button";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { StatusBadge } from "@/components/ui/Badge";
import { useAuth } from "@/app/AuthContext";
import { useAccessEvents } from "@/features/access-logs/useAccessEvents";
import { useFiles } from "@/features/files/useFiles";
import { formatTimestamp } from "@/lib/format";
import { ApiError } from "@/lib/apiError";
import type { AccessEvent } from "@/types/api";

const EMPTY_EVENTS: AccessEvent[] = [];
const DASHBOARD_LOADED_AT = Date.now();

const columns: Column<AccessEvent>[] = [
  { key: "time", header: "Time", render: (r) => <span className="font-mono text-xs">{formatTimestamp(r.timestamp)}</span> },
  { key: "file", header: "Requested File", render: (r) => <span className="font-medium text-[color:var(--color-text-primary)]">{r.filename}</span> },
  { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status ?? "COMPLETED"} /> },
];

export default function UserDashboardPage() {
  const { session } = useAuth();
  const username = session.status === "authenticated" ? session.user.username : "User";
  const events = useAccessEvents();
  const files = useFiles();

  const myEvents = events.data?.events ?? EMPTY_EVENTS;
  const recent = myEvents.slice(0, 5);

  const stats = useMemo(() => {
    const cutoff = DASHBOARD_LOADED_AT - 7 * 24 * 60 * 60 * 1000;
    const thisWeek = myEvents.filter((event) => new Date(event.timestamp).getTime() >= cutoff).length;
    const completed = myEvents.filter((event) => event.status === "COMPLETED").length;
    return { thisWeek, completed };
  }, [myEvents]);

  return (
    <div className="flex flex-col gap-6">
      {/* Welcome Banner */}
      <div className="relative overflow-hidden rounded-xl border border-[color:var(--color-border-accent)] bg-gradient-to-r from-[color:var(--color-surface-2)] via-[color:var(--color-surface-1)] to-[color:var(--color-bg-base)] p-6 shadow-lg">
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[color:var(--color-primary-500)]/30 bg-[color:var(--color-primary-500)]/10 px-2.5 py-0.5 text-xs font-semibold text-[color:var(--color-primary-400)]">
                <ShieldCheck size={13} /> Secure File Access
              </span>
            </div>
            <h1 className="mt-2 text-2xl font-bold tracking-tight text-[color:var(--color-text-primary)]">
              Welcome back, <span className="text-[color:var(--color-primary-400)]">{username}</span>
            </h1>
            <p className="mt-1 text-sm text-[color:var(--color-text-muted)] max-w-xl">
              Stay productive and secure. File access requests are monitored and protected by ADCS security policies.
            </p>
          </div>
          <Link to="/user/access">
            <Button variant="primary" className="gap-2 shadow-[var(--shadow-glow-primary)]">
              <Fingerprint size={16} /> Request Access
            </Button>
          </Link>
        </div>
      </div>

      {/* 4 Stat Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Total Requests" value={events.isError ? "—" : myEvents.length} icon={Activity} tone="primary" hint="Lifetime activity" />
        <MetricCard label="Completed Requests" value={events.isError ? "—" : stats.completed} icon={CheckCircle2} tone="success" hint="Requests processed" />
        <MetricCard label="Available Files" value={files.data?.count ?? "—"} icon={FileLock2} tone="secondary" hint="Protected repository" />
        <MetricCard label="Requests This Week" value={events.isError ? "—" : stats.thisWeek} icon={Activity} tone="primary" hint="Last seven days" />
      </div>

      {/* Main Content Split */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="flex items-center gap-2">
              <Clock size={16} className="text-[color:var(--color-primary-400)]" /> Recent File Requests
            </CardTitle>
            <Link to="/user/activity" className="text-xs font-medium text-[color:var(--color-primary-400)] hover:underline">
              View all
            </Link>
          </CardHeader>
          <CardBody>
            {events.isLoading ? (
              <LoadingState />
            ) : events.isError ? (
              <ErrorState kind={events.error instanceof ApiError ? events.error.kind : "unknown"} onRetry={() => void events.refetch()} />
            ) : recent.length === 0 ? (
              <EmptyState description="No activity recorded yet." />
            ) : (
              <DataTable columns={columns} rows={recent} getRowKey={(r) => `${r.filename}-${r.timestamp}`} />
            )}
          </CardBody>
        </Card>

        <div className="flex flex-col gap-6">
          <Card>
            <CardHeader>
              <CardTitle>Quick Actions</CardTitle>
            </CardHeader>
            <CardBody className="flex flex-col gap-2.5">
              <Link to="/user/access">
                <Button variant="secondary" className="w-full justify-start gap-2 text-xs">
                  <Fingerprint size={16} className="text-[color:var(--color-primary-400)]" /> Request File Access
                </Button>
              </Link>
              <Link to="/user/activity">
                <Button variant="secondary" className="w-full justify-start gap-2 text-xs">
                  <ScrollText size={16} className="text-[color:var(--color-primary-400)]" /> View Access Activity Log
                </Button>
              </Link>
              <Link to="/help">
                <Button variant="secondary" className="w-full justify-start gap-2 text-xs">
                  <HelpCircle size={16} className="text-[color:var(--color-text-muted)]" /> Security Guidelines & Help
                </Button>
              </Link>
            </CardBody>
          </Card>
        </div>
      </div>
    </div>
  );
}
