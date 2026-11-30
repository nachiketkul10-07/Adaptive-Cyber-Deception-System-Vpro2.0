import { PageHeader } from "@/components/ui/PageHeader";
import { FileAccessView } from "@/features/files/FileAccessView";

export default function FileAccessPage() {
  return (
    <>
      <PageHeader title="File Access" description="Request access to a protected file" />
      <FileAccessView />
    </>
  );
}
