import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Save, Sliders } from "lucide-react";
import { settingsApi } from "@/api/endpoints";
import { ApiError } from "@/lib/apiError";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { FormField, Input } from "@/components/ui/FormField";

export default function SettingsPage() {
  const queryClient = useQueryClient();
  const settings = useQuery({ queryKey: ["settings"], queryFn: settingsApi.get });
  const [draft, setDraft] = useState<{ moderate?: string; high?: string; suspiciousAnomaly?: string; highAnomaly?: string }>({});
  const moderate = draft.moderate ?? settings.data?.settings.risk_threshold_moderate?.value ?? "0.40";
  const high = draft.high ?? settings.data?.settings.risk_threshold_high?.value ?? "0.70";
  const suspiciousAnomaly = draft.suspiciousAnomaly ?? settings.data?.settings.suspicious_anomaly_threshold?.value ?? "0.95";
  const highAnomaly = draft.highAnomaly ?? settings.data?.settings.high_anomaly_threshold?.value ?? "0.99";
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: () => settingsApi.update({
      risk_threshold_moderate: { value: moderate, category: "risk" },
      risk_threshold_high: { value: high, category: "risk" },
      suspicious_anomaly_threshold: { value: suspiciousAnomaly, category: "behavior" },
      high_anomaly_threshold: { value: highAnomaly, category: "behavior" },
    }),
    onSuccess: async () => {
      setError(null);
      setMessage("Policy saved. Subsequent access requests use these thresholds.");
      await queryClient.invalidateQueries({ queryKey: ["settings"] });
    },
    onError: (err) => {
      setMessage(null);
      setError(err instanceof ApiError ? err.message : "Could not save policy.");
    },
  });

  if (settings.isLoading) return <LoadingState label="Loading system settings…" />;
  if (settings.isError) return <ErrorState kind={settings.error instanceof ApiError ? settings.error.kind : "unknown"} message={settings.error instanceof ApiError ? settings.error.message : undefined} onRetry={() => void settings.refetch()} />;

  return (
    <div className="flex flex-col gap-6">
      <div className="border-b border-[color:var(--color-border-subtle)] pb-4">
        <div className="flex items-center gap-2">
          <Sliders size={22} className="text-[color:var(--color-primary-400)]" />
          <h1 className="text-2xl font-bold tracking-tight text-[color:var(--color-text-primary)]">System &amp; Security Settings</h1>
        </div>
        <p className="mt-1 text-xs text-[color:var(--color-text-muted)]">Persisted response thresholds used by the backend decision pipeline. Behavior cutoffs are provisional and need representative holdout calibration.</p>
      </div>

      <Card>
        <CardHeader><CardTitle>Adaptive response thresholds</CardTitle></CardHeader>
        <CardBody>
          <form className="flex max-w-xl flex-col gap-4" onSubmit={(event) => { event.preventDefault(); setMessage(null); setError(null); save.mutate(); }}>
            <FormField label="Moderate risk threshold" htmlFor="risk-moderate">
              <Input id="risk-moderate" type="number" min="0.01" max="0.99" step="0.01" value={moderate} onChange={(event) => setDraft((current) => ({ ...current, moderate: event.target.value }))} required />
            </FormField>
            <FormField label="High risk threshold" htmlFor="risk-high">
              <Input id="risk-high" type="number" min="0.02" max="1" step="0.01" value={high} onChange={(event) => setDraft((current) => ({ ...current, high: event.target.value }))} required />
            </FormField>
            <FormField label="Suspicious anomaly threshold" htmlFor="anomaly-suspicious">
              <Input id="anomaly-suspicious" type="number" min="0" max="0.99" step="0.01" value={suspiciousAnomaly} onChange={(event) => setDraft((current) => ({ ...current, suspiciousAnomaly: event.target.value }))} required />
            </FormField>
            <FormField label="High anomaly threshold" htmlFor="anomaly-high">
              <Input id="anomaly-high" type="number" min="0.01" max="1" step="0.01" value={highAnomaly} onChange={(event) => setDraft((current) => ({ ...current, highAnomaly: event.target.value }))} required />
            </FormField>
            <p className="text-xs text-[color:var(--color-text-muted)]">Scores below moderate select ORIGINAL; scores from moderate to high select MODIFIED; scores at or above high select DECOY, subject to the additional sensitive-resource policies.</p>
            <p className="text-xs text-[color:var(--color-text-muted)]">Anomaly scores are empirical ranks from a per-user baseline. They are not calibrated probabilities; suspicious must be lower than high.</p>
            {message && <p role="status" className="text-sm text-[color:var(--color-success-400)]">{message}</p>}
            {error && (
              <p role="alert" className="text-sm text-[color:var(--color-critical-400)]">
                {error}
                {error.toLowerCase().includes("step-up") && (
                  <>
                    {" "}
                    <a href="/step-up" className="font-semibold underline hover:text-[color:var(--color-critical-300)]">
                      Click here to re-authenticate →
                    </a>
                  </>
                )}
              </p>
            )}
            <Button type="submit" disabled={save.isPending} className="w-fit gap-2"><Save size={15} />{save.isPending ? "Saving…" : "Save policy"}</Button>
          </form>
        </CardBody>
      </Card>
    </div>
  );
}
