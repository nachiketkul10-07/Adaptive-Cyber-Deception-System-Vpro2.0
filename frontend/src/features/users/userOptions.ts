export const CORPORATE_DEPARTMENTS = [
  "Engineering",
  "Information Security",
  "Security",
  "IT Operations",
  "Finance",
  "Human Resources",
  "Legal & Compliance",
  "Executive / Management",
  "Sales",
  "Marketing",
  "Operations",
  "Research & Development",
  "Research",
  "Data & Analytics",
  "Product Management",
  "Customer Support",
  "Procurement",
  "Audit & Risk",
  "Supply Chain & Logistics",
  "Corporate Communications",
] as const;

export const RESOURCE_SCOPE_OPTIONS = [
  { value: "ALL", label: "ALL — Full permitted sensitivity access" },
  { value: "DEPARTMENT", label: "DEPARTMENT — Own department files only" },
  { value: "ROLE:USER", label: "ROLE:USER — Employee-scoped resources" },
  { value: "ROLE:ANALYST", label: "ROLE:ANALYST — Security Analyst-scoped resources" },
  { value: "ROLE:ADMIN", label: "ROLE:ADMIN — Administrator-scoped resources" },
] as const;

export const FILE_ACCESS_SCOPE_OPTIONS = [
  { value: "ALL", label: "ALL — Organization-wide (All Departments & Roles)" },
  { value: "DEPARTMENT", label: "DEPARTMENT — Owner Department Only" },
  { value: "ROLE:USER", label: "ROLE:USER — Employees Only" },
  { value: "ROLE:ANALYST", label: "ROLE:ANALYST — Security Analysts Only" },
  { value: "ROLE:ADMIN", label: "ROLE:ADMIN — Administrators Only" },
  { value: "ROLE:ANALYST,ROLE:ADMIN", label: "ROLE:ANALYST,ROLE:ADMIN — Analysts & Administrators" },
  { value: "CUSTOM_USER", label: "USER:<username> — Specific User Only" },
] as const;

export const FILE_TYPE_OPTIONS = [
  "txt",
  "csv",
  "pdf",
  "docx",
  "xlsx",
  "json",
  "log",
  "yaml",
  "md",
] as const;

export const UNBLOCK_REASON_OPTIONS = [
  {
    value: "VERIFIED_FALSE_POSITIVE",
    label: "Verified False Positive (Authorized Activity)",
    safetyScore: 0.90,
    restoredTrust: 0.85,
    description: "Confirmed legitimate user action; minimal residual risk multiplier (1.04x).",
  },
  {
    value: "VERIFIED_TRAVEL_OR_VPN",
    label: "Verified Travel / Approved VPN Context",
    safetyScore: 0.75,
    restoredTrust: 0.75,
    description: "Location or device shift verified with user; moderate caution (1.10x).",
  },
  {
    value: "CREDENTIAL_RESET_AND_REMEDIATED",
    label: "Credential Reset & Endpoint Remediated",
    safetyScore: 0.60,
    restoredTrust: 0.65,
    description: "Password/MFA rotated after incident; elevated monitoring (1.16x).",
  },
  {
    value: "PROVISIONAL_SUPERVISED_ACCESS",
    label: "Provisional / Supervised Business Access",
    safetyScore: 0.35,
    restoredTrust: 0.50,
    description: "Temporary business exception under strict monitoring; high risk multiplier (1.26x).",
  },
] as const;
