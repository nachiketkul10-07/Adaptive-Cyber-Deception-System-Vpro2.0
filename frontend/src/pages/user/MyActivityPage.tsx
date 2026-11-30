import { PageHeader } from "@/components/ui/PageHeader";
import { MyActivityView } from "@/features/access-logs/MyActivityView";

export default function MyActivityPage() {
  return (
    <>
      <PageHeader title="My Activity" description="Your recent file access requests" />
      <MyActivityView />
    </>
  );
}
