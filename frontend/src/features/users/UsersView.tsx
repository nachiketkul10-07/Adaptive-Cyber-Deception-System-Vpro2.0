import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, KeyRound, MapPin, Pencil, ShieldCheck, ShieldOff, UserPlus, UserRoundCheck, UserRoundX, Users as UsersIcon } from "lucide-react";
import { usersApi } from "@/api/endpoints";
import { Card } from "@/components/ui/Card";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { SearchInput, Pagination } from "@/components/ui/SearchInput";
import { Button } from "@/components/ui/Button";
import { Chip } from "@/components/ui/Badge";
import { Modal } from "@/components/ui/Modal";
import { FormField, Input, Select } from "@/components/ui/FormField";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { useUsers } from "@/features/users/useUsers";
import { CreateUserDialog } from "@/features/users/CreateUserDialog";
import { EditUserDialog } from "@/features/users/EditUserDialog";
import { UNBLOCK_REASON_OPTIONS } from "@/features/users/userOptions";
import { UserLocationsMap } from "@/features/users/UserLocationsMap";
import { useClientTable } from "@/lib/useClientTable";
import { ApiError } from "@/lib/apiError";
import type { LoginLocation, SystemUser } from "@/types/api";

type UserManagementRow = SystemUser & {
  loginLocation?: LoginLocation;
  loginLocationState: "loading" | "unavailable" | "available";
};

const columns: Column<UserManagementRow>[] = [
  {
    key: "username",
    header: "User Identity",
    render: (r) => (
      <div className="flex items-center gap-2.5">
        <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[color:var(--color-primary-500)]/15 border border-[color:var(--color-primary-500)]/30 text-xs font-bold text-[color:var(--color-primary-400)]">
          {r.username.slice(0, 2).toUpperCase()}
        </div>
        <span className="font-semibold text-[color:var(--color-text-primary)]">{r.username}</span>
      </div>
    ),
  },
  { key: "role", header: "Role", render: (r) => <Chip>{r.role}</Chip> },
  { key: "department", header: "Department", render: (r) => <span className="font-medium text-[color:var(--color-text-secondary)]">{r.department}</span> },
  { key: "device", header: "Device", render: (r) => <span className="font-mono text-xs text-[color:var(--color-text-muted)]">{r.device}</span> },
  { key: "location", header: "Login Location", render: (r) => r.loginLocation ? (
    <div className="min-w-48 space-y-1 text-xs">
      <div className="flex items-center gap-1.5 text-[color:var(--color-text-primary)]">
        <MapPin size={13} />
        <span className="font-mono">
          {r.loginLocation.latitude.toFixed(5)}, {r.loginLocation.longitude.toFixed(5)}
        </span>
        {r.loginLocation.suspicious && <span className="font-semibold text-red-400">Review alert</span>}
      </div>
      <div className="text-[color:var(--color-text-muted)]">±{Math.round(r.loginLocation.accuracy_meters)} m · {new Date(r.loginLocation.captured_at).toLocaleString()}</div>
      <div className="text-[color:var(--color-text-muted)]">Browser reported · unverified</div>
    </div>
  ) : <span className="text-xs text-[color:var(--color-text-muted)]">{r.loginLocationState === "loading" ? "Loading location…" : r.loginLocationState === "unavailable" ? "Location unavailable" : "No consented login location"}</span> },
  {
    key: "account_status",
    header: "Account",
    render: (r) => (
      <div className="flex flex-col gap-1">
        <div className="flex items-center gap-1.5">
          <Chip>{r.account_status ?? "DISABLED"}</Chip>
          {r.containment_state === "SANDBOXED" && r.account_status !== "BLOCKED" && (
            <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-400 border border-amber-500/30">
              SANDBOXED
            </span>
          )}
        </div>
        {r.account_status === "BLOCKED" && r.blocked_reason && (
          <span className="max-w-52 truncate text-[11px] text-red-400" title={r.blocked_reason}>
            {r.blocked_reason}
          </span>
        )}
      </div>
    ),
  },
  { key: "actions", header: "Actions", render: (r) => <UserActions user={r} /> },
];

function UserActions({ user }: { user: SystemUser }) {
  const queryClient = useQueryClient();
  const [editOpen, setEditOpen] = useState(false);
  const [releaseMode, setReleaseMode] = useState<"unblock" | "unsandbox" | null>(null);
  const [unblockCategory, setUnblockCategory] = useState<string>(UNBLOCK_REASON_OPTIONS[0].value);
  const [unblockReason, setUnblockReason] = useState("");
  const [temporaryPassword, setTemporaryPassword] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const selectedUnblockProfile = UNBLOCK_REASON_OPTIONS.find((opt) => opt.value === unblockCategory) ?? UNBLOCK_REASON_OPTIONS[0];
  const action = useMutation({
    mutationFn: async (kind: "toggle" | "unblock" | "unsandbox" | "password" | "mfa"): Promise<{ message: string; user_id?: number; temporary_password?: string }> => {
      if (kind === "unblock") {
        return usersApi.unblock(user.id, {
          category: unblockCategory,
          reason: unblockReason.trim(),
        });
      }
      if (kind === "unsandbox") {
        return usersApi.unsandbox(user.id, {
          category: unblockCategory,
          reason: unblockReason.trim(),
        });
      }
      if (kind === "toggle") return user.account_status === "ACTIVE" || user.account_status === "PENDING_CREDENTIALS" ? usersApi.disable(user.id) : usersApi.enable(user.id);
      if (kind === "password") return usersApi.resetPassword(user.id);
      return usersApi.resetMfa(user.id);
    },
    onSuccess: async (result, kind) => {
      setTemporaryPassword(("temporary_password" in result ? result.temporary_password : null) ?? null);
      if (kind === "unblock" || kind === "unsandbox") {
        setReleaseMode(null);
        setUnblockReason("");
      }
      setNotice(
        kind === "unblock"
          ? "User removed from block and restored to valid access."
          : kind === "unsandbox"
            ? "User released from sandbox and restored to NORMAL containment."
            : kind === "toggle"
              ? "Account status updated."
              : kind === "mfa"
                ? "MFA reset. User must enroll again."
                : "Temporary password generated.",
      );
      await queryClient.invalidateQueries({ queryKey: ["users"] });
    },
    onError: (err) => setNotice(err instanceof ApiError ? err.message : "Administrative action failed."),
  });

  return <div className="flex min-w-56 flex-wrap items-center gap-1.5">
    <Button size="sm" variant="secondary" onClick={() => setEditOpen(true)} title="Edit user attributes">
      <Pencil size={13} /> Edit
    </Button>
    {user.account_status === "BLOCKED" ? (
      <Button size="sm" variant="primary" disabled={action.isPending} onClick={() => setReleaseMode("unblock")} title="Remove user from block and restore valid access">
        <ShieldCheck size={13} /> Unblock
      </Button>
    ) : (
      <>
        {user.containment_state === "SANDBOXED" && (
          <Button size="sm" variant="primary" disabled={action.isPending} onClick={() => setReleaseMode("unsandbox")} title="Release user from deception sandbox back to NORMAL">
            <ShieldCheck size={13} /> Un-sandbox
          </Button>
        )}
        <Button size="sm" variant="secondary" disabled={action.isPending} onClick={() => action.mutate("toggle")} title={user.account_status === "ACTIVE" || user.account_status === "PENDING_CREDENTIALS" ? "Disable account" : "Enable account"}>
          {user.account_status === "ACTIVE" || user.account_status === "PENDING_CREDENTIALS" ? <UserRoundX size={13} /> : <UserRoundCheck size={13} />}
          {user.account_status === "ACTIVE" || user.account_status === "PENDING_CREDENTIALS" ? "Disable" : "Enable"}
        </Button>
      </>
    )}
    <Button size="sm" variant="secondary" disabled={action.isPending} onClick={() => { setTemporaryPassword(null); action.mutate("password"); }} title="Issue a one-time password">
      <KeyRound size={13} /> Reset password
    </Button>
    <Button size="sm" variant="secondary" disabled={action.isPending} onClick={() => action.mutate("mfa")} title="Require MFA re-enrollment">
      <ShieldOff size={13} /> Reset MFA
    </Button>
    {notice && <span role="status" className="basis-full text-xs text-[color:var(--color-text-muted)]">{notice}</span>}
    {temporaryPassword && <code className="basis-full select-all break-all text-xs">One-time password: {temporaryPassword}</code>}
    {editOpen && <EditUserDialog user={user} open onClose={() => setEditOpen(false)} />}
    <Modal
      open={releaseMode !== null}
      onClose={() => setReleaseMode(null)}
      title={releaseMode === "unsandbox" ? `Release ${user.username} from Sandbox` : `Unblock ${user.username}`}
      footer={
        <>
          <Button size="sm" variant="secondary" onClick={() => setReleaseMode(null)}>Cancel</Button>
          <Button
            size="sm"
            variant="primary"
            disabled={action.isPending || unblockReason.trim().length < 10}
            onClick={() => action.mutate(releaseMode === "unsandbox" ? "unsandbox" : "unblock")}
          >
            {action.isPending
              ? releaseMode === "unsandbox"
                ? "Releasing…"
                : "Unblocking…"
              : releaseMode === "unsandbox"
                ? "Confirm Un-sandbox"
                : "Confirm Unblock"}
          </Button>
        </>
      }
    >
      <div className="space-y-3 text-sm">
        {user.blocked_reason && (
          <p className="rounded border border-red-500/30 bg-red-500/10 p-2.5 text-xs text-red-300">
            <strong>Block Reason:</strong> {user.blocked_reason}
          </p>
        )}
        <FormField label="Unblock Reason Category" htmlFor={`unblock-category-${user.id}`}>
          <Select
            id={`unblock-category-${user.id}`}
            value={unblockCategory}
            onChange={(e) => setUnblockCategory(e.target.value)}
          >
            {UNBLOCK_REASON_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label} (Safety {opt.safetyScore.toFixed(2)})
              </option>
            ))}
          </Select>
        </FormField>
        <div className="rounded border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] px-3 py-2 text-xs">
          <div className="flex items-center justify-between font-medium text-[color:var(--color-text-primary)]">
            <span>Assigned Safety Score: {selectedUnblockProfile.safetyScore.toFixed(2)}</span>
            <span>Restored Trust: {selectedUnblockProfile.restoredTrust.toFixed(2)}</span>
          </div>
          <p className="mt-1 text-[color:var(--color-text-muted)]">{selectedUnblockProfile.description}</p>
        </div>
        <FormField label="Verification Report / Incident Notes" htmlFor={`unblock-reason-${user.id}`}>
          <Input
            id={`unblock-reason-${user.id}`}
            value={unblockReason}
            onChange={(e) => setUnblockReason(e.target.value)}
            placeholder="Document ticket ID, user verification, or remediation details (min 10 chars)"
            required
          />
          {unblockReason.trim().length > 0 && unblockReason.trim().length < 10 && (
            <p className="text-xs text-amber-400">Please enter at least 10 characters explaining why access is safe to restore.</p>
          )}
        </FormField>
      </div>
    </Modal>
  </div>;
}

export function UsersView() {
  const { data, isLoading, isError, error, refetch } = useUsers();
  const locationQuery = useQuery({
    queryKey: ["user-login-locations"],
    queryFn: usersApi.loginLocations,
    staleTime: 2_000,
    refetchInterval: 5_000,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: true,
  });
  const [createOpen, setCreateOpen] = useState(false);
  const [roleFilter, setRoleFilter] = useState<string>("ALL");

  const filteredUsers = useMemo(() => {
    const users = data?.users.map((user) => ({
      ...user,
      loginLocation: locationQuery.data?.locations.find((location) => location.username === user.username),
      loginLocationState: locationQuery.isLoading ? "loading" as const : locationQuery.isError ? "unavailable" as const : "available" as const,
    }));
    if (!users) return [];
    if (roleFilter === "ALL") return users;
    return users.filter((u) => u.role === roleFilter);
  }, [data, locationQuery.data, locationQuery.isError, locationQuery.isLoading, roleFilter]);

  const table = useClientTable(filteredUsers, (row, q) => row.username.toLowerCase().includes(q) || row.department.toLowerCase().includes(q));

  return (
    <div className="flex flex-col gap-6">
      {/* View Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[color:var(--color-border-subtle)] pb-4">
        <div>
          <div className="flex items-center gap-2">
            <UsersIcon size={22} className="text-[color:var(--color-primary-400)]" />
            <h1 className="text-2xl font-bold tracking-tight text-[color:var(--color-text-primary)]">User Management</h1>
          </div>
          <p className="text-xs text-[color:var(--color-text-muted)] mt-1">Manage system accounts, assign security roles, and monitor user identities.</p>
        </div>
        <Button size="sm" onClick={() => setCreateOpen(true)} className="gap-2 shadow-[var(--shadow-glow-primary)]">
          <UserPlus size={15} /> Add User Account
        </Button>
      </div>

      {locationQuery.data?.locations.some((location) => location.suspicious) && <div role="alert" className="flex items-start gap-2 rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-300">
        <AlertTriangle size={17} className="mt-0.5 shrink-0" />
        <span><strong>Suspicious login location change needs review.</strong> Browser-reported locations are unverified signals and do not establish a person’s actual location. Review the related alert before taking action.</span>
      </div>}
      {locationQuery.isError && <p role="status" className="text-xs text-[color:var(--color-text-muted)]">Login-location telemetry is unavailable. User accounts remain available below.</p>}

      <UserLocationsMap users={filteredUsers} />

      <Card className="p-5">
        {isLoading ? (
          <LoadingState label="Loading users…" />
        ) : isError ? (
          <ErrorState kind={error instanceof ApiError ? error.kind : "unknown"} message={error instanceof ApiError ? error.message : undefined} onRetry={() => void refetch()} />
        ) : (
          <>
            {/* Table Controls Header */}
            <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="w-full sm:w-72">
                <SearchInput value={table.query} onChange={table.setQuery} placeholder="Search username or department…" />
              </div>
              <div className="flex items-center gap-2">
                <label htmlFor="role-filter" className="text-xs text-[color:var(--color-text-muted)]">Role:</label>
                <select
                  id="role-filter"
                  value={roleFilter}
                  onChange={(e) => setRoleFilter(e.target.value)}
                  className="rounded-[var(--radius-md)] border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] px-3 py-1.5 text-xs text-[color:var(--color-text-primary)] focus:border-[color:var(--color-border-accent)] focus:outline-none"
                >
                  <option value="ALL">All Roles</option>
                  <option value="ADMIN">ADMIN</option>
                  <option value="ANALYST">ANALYST</option>
                  <option value="USER">USER</option>
                </select>
              </div>
            </div>

            {table.total === 0 ? (
              <EmptyState description="No users match the search criteria." />
            ) : (
              <>
                <DataTable columns={columns} rows={table.rows} getRowKey={(r) => r.id} />
                <div className="mt-4 flex flex-col sm:flex-row items-center justify-between gap-3">
                  <span className="text-xs text-[color:var(--color-text-muted)]">
                    Showing {table.rows.length} of {table.total} users
                  </span>
                  <Pagination page={table.page} totalPages={table.totalPages} onChange={table.setPage} />
                </div>
              </>
            )}
          </>
        )}
      </Card>

      <CreateUserDialog open={createOpen} onClose={() => setCreateOpen(false)} />
    </div>
  );
}
