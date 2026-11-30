import { PageHeader } from "@/components/ui/PageHeader";
import { MyFilesView } from "@/features/files/MyFilesView";

export default function MyFilesPage() {
  return (
    <>
      <PageHeader title="My Files" description="Protected files and access controls" />
      <MyFilesView />
    </>
  );
}
