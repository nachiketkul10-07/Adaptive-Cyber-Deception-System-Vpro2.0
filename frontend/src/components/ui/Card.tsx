import type { HTMLAttributes, MouseEvent } from "react";
import { cn } from "@/lib/cn";

export function Card({ className, children, onMouseMove, ...props }: HTMLAttributes<HTMLDivElement>) {
  function handleMouseMove(e: MouseEvent<HTMLDivElement>) {
    const rect = e.currentTarget.getBoundingClientRect();
    e.currentTarget.style.setProperty("--mx", `${e.clientX - rect.left}px`);
    e.currentTarget.style.setProperty("--my", `${e.clientY - rect.top}px`);
    if (onMouseMove) onMouseMove(e);
  }

  return (
    <div
      onMouseMove={handleMouseMove}
      className={cn(
        "cyber-card rounded-[var(--radius-lg)] border border-[color:var(--color-border-default)] bg-[color:var(--color-surface-1)] shadow-[var(--shadow-card)]",
        className,
      )}
      {...props}
    >
      <div className="cyber-hud-corners h-full w-full">{children}</div>
    </div>
  );
}

export function CardHeader({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("flex items-center justify-between px-5 pt-4 pb-3", className)} {...props} />;
}

export function CardTitle({ className, ...props }: HTMLAttributes<HTMLHeadingElement>) {
  return <h3 className={cn("text-sm font-semibold text-[color:var(--color-text-primary)]", className)} {...props} />;
}

export function CardBody({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("px-5 pb-5", className)} {...props} />;
}
