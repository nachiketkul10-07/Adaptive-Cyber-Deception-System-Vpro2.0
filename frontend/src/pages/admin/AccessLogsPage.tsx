import { PageHeader } from "@/components/ui/PageHeader";
import { AccessLogsView } from "@/features/access-logs/AccessLogsView";

export default function AdminAccessLogsPage() {
  return (
    <>
      <PageHeader title="Access Logs" description="Track all file access requests" />
      <AccessLogsView />
    </>
  );
}
