import type { ReactNode } from "react";
import { ADCSBrand } from "@/components/brand/ADCSBrand";
import { ShieldMark } from "@/components/brand/ShieldMark";
import { ThemeToggleButton } from "@/features/theme/ThemeToggleButton";

export function AuthLayout({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <div className="relative flex min-h-svh w-full items-center justify-center overflow-hidden bg-[color:var(--color-bg-base)] p-4 lg:p-0">
      {/* Background Cyber Grid Pattern */}
      <div className="circuit-motif absolute inset-0 pointer-events-none opacity-40" />

      {/* Atmospheric Radial Glow behind Hero */}
      <div className="absolute -left-20 -top-20 h-96 w-96 rounded-full bg-[color:var(--color-primary-500)]/10 blur-3xl pointer-events-none" />
      <div className="absolute -bottom-20 -right-20 h-96 w-96 rounded-full bg-[color:var(--color-secondary-500)]/5 blur-3xl pointer-events-none" />

      {/* Split Screen Layout Container */}
      <div className="relative z-10 flex w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-[color:var(--color-border-default)] bg-[color:var(--color-bg-raised)]/90 shadow-2xl backdrop-blur-md lg:flex-row">
        
        {/* Left / Hero Section (Matching Approved ADCS Reference Panel 1) */}
        <div className="relative flex flex-1 flex-col justify-between border-b border-[color:var(--color-border-subtle)] bg-gradient-to-br from-[color:var(--color-surface-1)] to-[color:var(--color-bg-base)] p-8 lg:border-b-0 lg:border-r lg:p-12">
          {/* Top Brand Mark */}
          <div>
            <ADCSBrand variant="full" />
          </div>

          {/* Center Graphic & Storytelling (Shield motif matching reference) */}
          <div className="my-8 flex flex-col items-center text-center">
            <div className="relative mb-6 flex h-36 w-36 items-center justify-center rounded-full bg-gradient-to-b from-[color:var(--color-primary-500)]/20 to-transparent p-1 shadow-[var(--shadow-glow-primary)]">
              <div className="flex h-full w-full items-center justify-center rounded-full border border-[color:var(--color-border-accent)] bg-[color:var(--color-bg-base)]/80 backdrop-blur-sm">
                <ShieldMark size={72} />
              </div>
            </div>

            <h2 className="text-2xl font-bold tracking-tight text-[color:var(--color-text-primary)] sm:text-3xl">
              Predict. Protect.<br />
              <span className="text-[color:var(--color-primary-500)]">Deceive. Stay Ahead.</span>
            </h2>

            <p className="mt-3 max-w-xs text-xs sm:text-sm text-[color:var(--color-text-muted)]">
              Intelligent Protection for Smarter Organizations. Real-time deception telemetry and adaptive security responses.
            </p>
          </div>

          {/* Bottom Security Footer */}
          <div className="flex items-center justify-between text-xs text-[color:var(--color-text-muted)] border-t border-[color:var(--color-border-subtle)] pt-4">
            <span>Adaptive Cyber Deception System</span>
            <span className="font-mono text-[10px] text-[color:var(--color-primary-500)]">v2.4 SECURED</span>
          </div>
        </div>

        {/* Right / Authentication Form Section */}
        <div className="flex w-full flex-1 flex-col justify-center p-6 sm:p-10 lg:w-[460px] lg:flex-none">
          <div className="mb-4 flex justify-end">
            <ThemeToggleButton />
          </div>
          <div className="mb-6">
            <h1 className="text-2xl font-bold text-[color:var(--color-text-primary)]">{title}</h1>
            <p className="mt-1 text-sm text-[color:var(--color-text-muted)]">{subtitle}</p>
          </div>

          <div>{children}</div>
        </div>

      </div>
    </div>
  );
}
