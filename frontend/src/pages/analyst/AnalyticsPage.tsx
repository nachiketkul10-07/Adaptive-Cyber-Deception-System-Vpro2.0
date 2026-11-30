import { PageHeader } from "@/components/ui/PageHeader";
import { AnalyticsView } from "@/features/analytics/AnalyticsView";

export default function AnalystAnalyticsPage() {
  return (
    <>
      <PageHeader title="Analytics" description="Security trends across the organization" />
      <AnalyticsView />
    </>
  );
}
