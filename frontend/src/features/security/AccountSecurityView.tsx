import { LogOut, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { StatusBadge } from "@/components/ui/Badge";
import { useAuth } from "@/app/AuthContext";
import { roleLabel } from "@/features/navigation/navConfig";

export function AccountSecurityView({ note }: { note?: string }) {
  const { session, logout } = useAuth();
  if (session.status !== "authenticated") return null;
  const { user } = session;

  return (
    <div className="flex flex-col gap-4">
      <Card>
        <CardHeader>
          <CardTitle>Account</CardTitle>
        </CardHeader>
        <CardBody className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field label="Username" value={user.username} />
          <Field label="Role" value={roleLabel[user.role as keyof typeof roleLabel]} />
          <Field label="Department" value={user.department} />
          <Field label="Multi-factor authentication" value={<StatusBadge status={user.mfaVerified ? "RESOLVED" : "OPEN"} />} />
        </CardBody>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Session</CardTitle>
        </CardHeader>
        <CardBody className="flex flex-col gap-4">
          <p className="flex items-center gap-2 text-sm text-[color:var(--color-text-secondary)]">
            <ShieldCheck size={16} className="text-[color:var(--color-primary-500)]" />
            You have an active, server-managed session. Signing out revokes it immediately.
          </p>
          {note && <p className="text-xs text-[color:var(--color-text-muted)]">{note}</p>}
          <Button variant="secondary" size="sm" className="w-fit" onClick={() => void logout()}>
            <LogOut size={15} /> Log out
          </Button>
        </CardBody>
      </Card>
    </div>
  );
}

function Field({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div>
      <p className="text-xs text-[color:var(--color-text-muted)]">{label}</p>
      <p className="mt-0.5 text-sm font-medium text-[color:var(--color-text-primary)]">{value}</p>
    </div>
  );
}
