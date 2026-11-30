import { BookOpen, FileLock2, Fingerprint, ShieldCheck } from "lucide-react";
import { useAuth } from "@/app/AuthContext";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";

const guidance = {
  USER: [
    {
      title: "Request a protected file",
      text: "Open My Files to see resources currently available to your account. Choose Request access to submit a request. The file delivered to you may be restricted by the system's security policy.",
    },
    {
      title: "Review your activity",
      text: "My Activity lists your own completed requests, their timestamps, and a request reference. It does not show internal risk or monitoring details.",
    },
    {
      title: "Keep your account secure",
      text: "Use a unique password, complete multi-factor enrollment when prompted, and sign out on shared devices. Contact your ADCS administrator if your account or authenticator needs recovery.",
    },
  ],
  ANALYST: [
    {
      title: "Review security events",
      text: "Access Logs and Risk Monitoring show persisted access decisions. Use request references and trace records to correlate an event before recording analyst feedback.",
    },
    {
      title: "Validate a deception trace",
      text: "Submit observed content containing an ADCS trace marker in Deception / Trace. A match creates or returns the correlated alert; repeated submissions do not create duplicate feedback for the same trace.",
    },
    {
      title: "Record an assessment",
      text: "Analyst feedback must reference an existing access event for the same user. Serving a modified file or decoy is not by itself evidence that the user acted maliciously.",
    },
  ],
  ADMIN: [
    {
      title: "Manage accounts",
      text: "Create accounts, provision the one-time temporary credential, and manage account status, scope, sensitivity ceiling, and MFA recovery from Users. Temporary credentials must be shared securely and changed at first sign-in.",
    },
    {
      title: "Manage protected resources",
      text: "Register only files stored under the configured originals directory. Set explicit sensitivity, department, status, and resource scope; registration alone does not authorize every user.",
    },
    {
      title: "Change the active response thresholds",
      text: "Settings persists moderate/high risk and suspicious/high anomaly thresholds. Changes require a recent step-up check and affect subsequent eligible file requests. Anomaly cutoffs are provisional score-rank heuristics, not calibrated probabilities.",
    },
  ],
} as const;

export default function HelpPage() {
  const { session } = useAuth();
  if (session.status !== "authenticated") return null;
  const items = guidance[session.user.role];

  return (
    <div className="flex flex-col gap-6">
      <div className="border-b border-[color:var(--color-border-subtle)] pb-4">
        <div className="flex items-center gap-2">
          <BookOpen size={22} className="text-[color:var(--color-primary-400)]" />
          <h1 className="text-2xl font-bold tracking-tight text-[color:var(--color-text-primary)]">Help &amp; Guidance</h1>
        </div>
        <p className="mt-1 text-sm text-[color:var(--color-text-muted)]">Instructions for the ADCS workflows available to your account.</p>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {items.map((item, index) => {
          const Icon = index === 0 ? FileLock2 : index === 1 ? Fingerprint : ShieldCheck;
          return (
            <Card key={item.title}>
              <CardHeader>
                <CardTitle className="flex items-center gap-2"><Icon size={17} className="text-[color:var(--color-primary-400)]" />{item.title}</CardTitle>
              </CardHeader>
              <CardBody>
                <p className="text-sm leading-6 text-[color:var(--color-text-secondary)]">{item.text}</p>
              </CardBody>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
