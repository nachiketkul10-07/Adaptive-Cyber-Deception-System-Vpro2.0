import type { ButtonHTMLAttributes } from "react";
import { cn } from "@/lib/cn";

type Variant = "primary" | "secondary" | "ghost" | "danger";
type Size = "sm" | "md";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
}

const base =
  "inline-flex items-center justify-center gap-2 rounded-[var(--radius-md)] font-medium transition-colors duration-150 disabled:opacity-50 disabled:cursor-not-allowed";

const variants: Record<Variant, string> = {
  primary:
    "bg-[color:var(--color-primary-500)] text-[#03100e] hover:bg-[color:var(--color-primary-400)] shadow-[var(--shadow-glow-primary)]",
  secondary:
    "bg-[color:var(--color-surface-3)] text-[color:var(--color-text-primary)] border border-[color:var(--color-border-default)] hover:border-[color:var(--color-border-accent)]",
  ghost: "text-[color:var(--color-text-secondary)] hover:bg-[color:var(--color-surface-2)] hover:text-[color:var(--color-text-primary)]",
  danger: "bg-[color:var(--color-critical-500)] text-[#1a0505] hover:bg-[color:var(--color-critical-400)]",
};

const sizes: Record<Size, string> = {
  sm: "h-8 px-3 text-sm",
  md: "h-10 px-4 text-sm",
};

export function Button({ variant = "primary", size = "md", className, ...props }: ButtonProps) {
  return <button className={cn(base, variants[variant], sizes[size], className)} {...props} />;
}
