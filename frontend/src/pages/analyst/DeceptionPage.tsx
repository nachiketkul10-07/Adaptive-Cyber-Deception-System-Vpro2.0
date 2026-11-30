import { PageHeader } from "@/components/ui/PageHeader";
import { DeceptionView } from "@/features/deception/DeceptionView";

export default function AnalystDeceptionPage() {
  return (
    <>
      <PageHeader title="Deception / Trace Monitor" description="Trace and deception activity" />
      <DeceptionView />
    </>
  );
}
