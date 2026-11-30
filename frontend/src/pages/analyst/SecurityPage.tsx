import { PageHeader } from "@/components/ui/PageHeader";
import { AccountSecurityView } from "@/features/security/AccountSecurityView";

export default function AnalystSecurityPage() {
  return (
    <>
      <PageHeader title="Security" description="Your account and session" />
      <AccountSecurityView />
    </>
  );
}
