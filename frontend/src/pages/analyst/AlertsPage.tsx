import { PageHeader } from "@/components/ui/PageHeader";
import { AlertsView } from "@/features/alerts/AlertsView";

export default function AnalystAlertsPage() {
  return (
    <>
      <PageHeader title="Alerts" description="Security alerts requiring investigation" />
      <AlertsView canTransition />
    </>
  );
}
