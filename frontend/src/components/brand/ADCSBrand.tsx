import { ShieldMark } from "@/components/brand/ShieldMark";

interface ADCSBrandProps {
  variant?: "full" | "compact";
  className?: string;
}

/** ADCS name + shield mark, with an optional tagline for full-size hero use. */
export function ADCSBrand({ variant = "full", className = "" }: ADCSBrandProps) {
  if (variant === "compact") {
    return (
      <div className={`flex items-center gap-2.5 ${className}`}>
        <ShieldMark size={28} />
        <span className="text-sm font-semibold tracking-wide text-[color:var(--color-text-primary)]">ADCS</span>
      </div>
    );
  }

  return (
    <div className={`flex items-center gap-3 ${className}`}>
      <ShieldMark size={44} />
      <div>
        <div className="text-xl font-bold leading-tight tracking-tight text-[color:var(--color-text-primary)]">ADCS</div>
        <div className="text-xs text-[color:var(--color-text-muted)]">Adaptive Cyber Deception System</div>
      </div>
    </div>
  );
}
