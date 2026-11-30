import { PageHeader } from "@/components/ui/PageHeader";
import { RiskMonitoringView } from "@/features/risk/RiskMonitoringView";

export default function AnalystRiskPage() {
  return (
    <>
      <PageHeader title="Risk Monitoring" description="Risk trends, distribution and trust telemetry" />
      <RiskMonitoringView />
    </>
  );
}
