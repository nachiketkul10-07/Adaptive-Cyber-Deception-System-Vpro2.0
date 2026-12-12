import { apiRequest, apiRequestRaw } from "@/api/client";
import type {
  AccessEvent,
  AlertStatusHistoryEntry,
  ProtectedFile,
  SecurityAlert,
  SystemStats,
  SystemUser,
  TraceCheckResult,
  TrustRecord,
  FileAccessHeaders,
  AuditEntry,
  LiveSimulationScenario,
  TimedFileRequest,
  TraceRecord,
  SandboxActivityEntry,
  UserCreateInput,
  UserUpdateInput,
  AnalystFeedbackType,
  FeedbackRecord,
  LoginLocation,
} from "@/types/api";

export const usersApi = {
  list: () => apiRequest<{ count: number; users: SystemUser[] }>("/users"),
  loginLocations: () => apiRequest<{ count: number; locations: LoginLocation[] }>("/users/login-locations"),
  get: (id: number) => apiRequest<{ user: SystemUser }>(`/users/${id}`),
  create: (input: UserCreateInput) =>
    apiRequest<{ message: string; username: string; user_id: string; temporary_password?: string; mfa_secret?: string; mfa_provisioning_uri?: string }>("/users", { method: "POST", body: input }),
  update: (id: number, input: UserUpdateInput) =>
    apiRequest<{ message: string; user_id: number }>(`/users/${id}`, { method: "PATCH", body: input }),
  disable: (id: number) => apiRequest<{ message: string; user_id: number }>(`/users/${id}/disable`, { method: "POST" }),
  enable: (id: number) => apiRequest<{ message: string; user_id: number }>(`/users/${id}/enable`, { method: "POST" }),
  unblock: (id: number, payload: { category: string; reason: string }) =>
    apiRequest<{
      message: string;
      user_id: number;
      username: string;
      category: string;
      safety_score: number;
      restored_trust: number;
    }>(`/users/${id}/unblock`, { method: "POST", body: payload }),
  unsandbox: (id: number, payload: { category: string; reason: string }) =>
    apiRequest<{
      message: string;
      user_id: number;
      username: string;
      containment_state: string;
      category: string;
      safety_score: number;
      restored_trust: number;
    }>(`/users/${id}/unsandbox`, { method: "POST", body: payload }),
  resetPassword: (id: number) => apiRequest<{ message: string; temporary_password: string }>(`/users/${id}/reset-password`, { method: "POST" }),
  resetMfa: (id: number) => apiRequest<{ message: string }>(`/users/${id}/reset-mfa`, { method: "POST" }),
};

export const filesApi = {
  list: () => apiRequest<{ count: number; files: ProtectedFile[]; suspicious_mode?: boolean; controlled_environment?: boolean; pre_approved_files?: string[] }>("/files"),
  get: (id: number) => apiRequest<{ file: ProtectedFile }>(`/files/${id}`),
  create: (input: Partial<ProtectedFile> & { filename: string; owner_department: string; sensitivity: number; file_type: string }) =>
    apiRequest<{ message: string; filename: string; resource_id: string }>("/files", { method: "POST", body: input }),
  upload: (input: {
    filename: string;
    content_base64: string;
    owner_department: string;
    sensitivity: number;
    file_type: string;
    access_scope?: string;
    status?: string;
  }) =>
    apiRequest<{ message: string; filename: string; resource_id: string; bytes: number }>("/files/upload", {
      method: "POST",
      body: input,
    }),
  update: (id: number, input: Partial<ProtectedFile>) =>
    apiRequest<{ message: string; file_id: number }>(`/files/${id}`, { method: "PATCH", body: input }),
  preview: (id: number) =>
    apiRequest<{
      file_id: number;
      filename: string;
      file_type: string;
      owner_department: string;
      sensitivity: number;
      access_scope: string;
      size_bytes: number;
      is_binary: boolean;
      text_preview: string | null;
    }>(`/files/${id}/preview`),
  downloadOriginal: (id: number) => apiRequestRaw(`/files/${id}/download`),
  variants: (id: number) =>
    apiRequest<{
      file_id: number;
      filename: string;
      modified_count: number;
      decoy_count: number;
      variants: {
        trace_id: string;
        username: string;
        response_mode: string;
        generated_file: string;
        timestamp: string;
        status: string;
        has_cached_artifact: boolean;
      }[];
    }>(`/files/${id}/variants`),
  previewVariant: (id: number, traceId: string) =>
    apiRequest<{
      file_id: number;
      filename: string;
      trace_id: string;
      response_mode: string;
      username: string;
      timestamp: string;
      stored_on_disk: boolean;
      size_bytes: number;
      is_binary: boolean;
      text_preview: string | null;
    }>(`/files/${id}/variants/${encodeURIComponent(traceId)}/preview`),
  delete: (id: number) => apiRequest<{ message: string; file_id: number }>(`/files/${id}`, { method: "DELETE" }),
};

export const alertsApi = {
  list: () => apiRequest<{ count: number; alerts: SecurityAlert[] }>("/alerts"),
  history: (id: number) => apiRequest<{
    alert_id: number;
    count: number;
    history: AlertStatusHistoryEntry[];
    integrity_verified: boolean;
  }>(`/alerts/${id}/history`),
  updateStatus: (id: number, status: SecurityAlert["status"]) =>
    apiRequest<SecurityAlert>(`/alerts/${id}`, { method: "PATCH", body: { status } }),
};

export const trustApi = {
  list: () => apiRequest<{ count: number; trust: TrustRecord[] }>("/trust"),
};

export const feedbackApi = {
  list: () => apiRequest<{ count: number; feedback: FeedbackRecord[] }>("/feedback"),
  submit: (input: { event_id: number; username: string; feedback_type: AnalystFeedbackType; trace_id?: string; details?: string }) =>
    apiRequest<{ message: string; feedback: { feedback_id: number; username: string; feedback_type: AnalystFeedbackType; old_trust: number; new_trust: number } }>("/feedback", { method: "POST", body: input }),
};

export const accessEventsApi = {
  list: () => apiRequest<{ count: number; events: AccessEvent[] }>("/access-events"),
};

export const statsApi = {
  get: () => apiRequest<SystemStats>("/stats"),
};

export const traceApi = {
  list: () => apiRequest<{ count: number; traces: TraceRecord[] }>("/traces"),
  check: (content: string) => apiRequest<TraceCheckResult>("/trace/check", { method: "POST", body: { content } }),
  checkFile: (filename: string, content_base64: string) =>
    apiRequest<TraceCheckResult>("/trace/check-file", { method: "POST", body: { filename, content_base64 } }),
};

export const timedFileRequestsApi = {
  create: (filename: string, device = "Web Browser (ADCS Frontend)") =>
    apiRequest<TimedFileRequest>("/file-requests", { method: "POST", body: { filename, device } }),
  mine: () => apiRequest<{ count: number; requests: TimedFileRequest[] }>("/file-requests/mine"),
  pending: () => apiRequest<{ count: number; requests: TimedFileRequest[] }>("/file-requests/pending"),
  get: (uuid: string) => apiRequest<TimedFileRequest>(`/file-requests/${uuid}`),
  approve: (uuid: string, note?: string) =>
    apiRequest<TimedFileRequest>(`/file-requests/${uuid}/approve`, { method: "POST", body: { note } }),
  deny: (uuid: string, note?: string) =>
    apiRequest<TimedFileRequest>(`/file-requests/${uuid}/deny`, { method: "POST", body: { note } }),
  download: (uuid: string) => apiRequestRaw(`/file-requests/${uuid}/download`),
};

export const preApprovalsApi = {
  list: () => apiRequest<{ count: number; pre_approvals: import("@/types/api").FilePreApproval[] }>("/file-pre-approvals"),
  create: (input: { username: string; filename: string; note?: string }) =>
    apiRequest<import("@/types/api").FilePreApproval>("/file-pre-approvals", { method: "POST", body: input }),
  revoke: (uuid: string) =>
    apiRequest<{ message: string; pre_approval_uuid: string }>(`/file-pre-approvals/${uuid}/revoke`, { method: "POST" }),
};

export const sandboxApi = {
  status: () => apiRequest<{ username: string; containment_state: string; account_status: string }>("/sandbox/status"),
  activity: (username?: string, limit = 100) =>
    apiRequest<{ count: number; activity: SandboxActivityEntry[] }>(
      `/sandbox/activity?limit=${limit}${username ? `&username=${encodeURIComponent(username)}` : ""}`,
    ),
};

export const simulationApi = {
  run: (scenarioId = "ALL") =>
    apiRequest<{ count: number; scenarios: LiveSimulationScenario[] }>("/simulation/run", {
      method: "POST",
      body: { scenario_id: scenarioId },
    }),
};

export const settingsApi = {
  get: () => apiRequest<{ settings: Record<string, { value: string; category: string }> }>("/settings"),
  update: (settings: Record<string, { value: string; category: string } | string>) =>
    apiRequest<{ settings: Record<string, { value: string; category: string }> }>("/settings", { method: "PATCH", body: { settings } }),
};

export const auditLogApi = {
  list: (limit = 100, offset = 0) => apiRequest<{
    count: number;
    audit_log: AuditEntry[];
    integrity: {
      valid: boolean;
      status: string;
      checked: number;
      first_invalid_id: number | null;
      anchor?: string;
    };
  }>(`/audit-log?limit=${limit}&offset=${offset}`),
};

function parseHeaderNumber(res: Response, name: string): number {
  const raw = res.headers.get(name);
  return raw ? Number(raw) : 0;
}

export const fileAccessApi = {
  async request(filename: string, username: string, device: string): Promise<{ blob: Blob; headers: FileAccessHeaders }> {
    const res = await apiRequestRaw("/files/access", {
      method: "POST",
      body: { filename, username, device },
    });
    const headers: FileAccessHeaders = {
      riskScore: parseHeaderNumber(res, "X-ADCS-Risk-Score"),
      effectiveRisk: parseHeaderNumber(res, "X-ADCS-Effective-Risk"),
      trust: parseHeaderNumber(res, "X-ADCS-Trust"),
      riskLevel: (res.headers.get("X-ADCS-Risk-Level") as FileAccessHeaders["riskLevel"]) ?? "LOW",
      responseMode: (res.headers.get("X-ADCS-Response-Mode") as FileAccessHeaders["responseMode"]) ?? "ORIGINAL",
      traceId: res.headers.get("X-ADCS-Trace-ID") ?? undefined,
    };
    return { blob: await res.blob(), headers };
  },
};
