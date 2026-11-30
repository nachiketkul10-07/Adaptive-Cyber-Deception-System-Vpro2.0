import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { ADCSBrand } from "@/components/brand/ADCSBrand";
import { Card } from "@/components/ui/Card";

interface StatusScreenProps {
  icon: LucideIcon;
  title: string;
  description: string;
  tone?: "neutral" | "critical";
  action?: ReactNode;
}

export function StatusScreen({ icon: Icon, title, description, tone = "neutral", action }: StatusScreenProps) {
  return (
    <div className="circuit-motif flex min-h-svh items-center justify-center bg-[color:var(--color-bg-base)] p-4">
      <div className="w-full max-w-md text-center">
        <div className="mb-8 flex justify-center">
          <ADCSBrand />
        </div>
        <Card className="flex flex-col items-center gap-4 p-8">
          <span
            className="flex h-14 w-14 items-center justify-center rounded-full"
            style={{
              background: tone === "critical" ? "#3d1414" : "var(--color-surface-3)",
              color: tone === "critical" ? "var(--color-critical-400)" : "var(--color-primary-500)",
            }}
          >
            <Icon size={26} />
          </span>
          <h1 className="text-lg font-semibold text-[color:var(--color-text-primary)]">{title}</h1>
          <p className="text-sm text-[color:var(--color-text-muted)]">{description}</p>
          {action}
        </Card>
      </div>
    </div>
  );
}
