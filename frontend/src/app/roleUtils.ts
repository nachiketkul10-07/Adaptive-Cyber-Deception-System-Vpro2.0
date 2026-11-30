import type { AppRole } from "@/types/auth";

export function homePathForRole(role: AppRole): string {
  if (role === "ADMIN") return "/admin";
  if (role === "ANALYST") return "/analyst";
  return "/user";
}
