import { AdminPendingRequestsPanel } from "@/features/files/AdminPendingRequestsPanel";
import { ProtectedFilesView } from "@/features/files/ProtectedFilesView";

export default function AdminFilesPage() {
  return (
    <>
      <AdminPendingRequestsPanel />
      <ProtectedFilesView />
    </>
  );
}
