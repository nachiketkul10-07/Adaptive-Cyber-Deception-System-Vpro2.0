import type { ReactNode } from "react";
import { CyberText } from "@/components/ui/CyberText";

interface PageHeaderProps {
  title: string;
  description?: string;
  actions?: ReactNode;
}

export function PageHeader({ title, description, actions }: PageHeaderProps) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 className="text-lg font-semibold text-[color:var(--color-text-primary)]">
          <CyberText text={title} />
        </h1>
        {description && <p className="mt-0.5 text-sm text-[color:var(--color-text-muted)]">{description}</p>}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  );
}
