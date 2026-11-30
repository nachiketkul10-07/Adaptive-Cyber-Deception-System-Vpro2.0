// Centralized environment access. Nothing else in the app should read
// import.meta.env directly, so the API base URL only has one owner.
export const env = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL ?? "/api",
} as const;
