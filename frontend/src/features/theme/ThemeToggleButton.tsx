import { Moon, Sun } from "lucide-react";
import { useTheme } from "@/features/theme/useTheme";

export function ThemeToggleButton({ compact = false }: { compact?: boolean }) {
  const { theme, toggleTheme } = useTheme();
  const isDark = theme === "dark";

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
      title={isDark ? "Switch to Emerald Sentinel Light mode" : "Switch to Emerald Sentinel Dark mode"}
      className="inline-flex items-center gap-1.5 rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] px-2.5 py-1.5 text-xs font-medium text-[color:var(--color-text-secondary)] transition-colors hover:border-[color:var(--color-border-accent)] hover:bg-[color:var(--color-surface-2)] hover:text-[color:var(--color-text-primary)]"
    >
      {isDark ? <Sun size={15} className="text-[color:var(--color-secondary-400)]" /> : <Moon size={15} className="text-[color:var(--color-primary-600)]" />}
      {!compact && <span className="hidden sm:inline">{isDark ? "Light" : "Dark"}</span>}
    </button>
  );
}
