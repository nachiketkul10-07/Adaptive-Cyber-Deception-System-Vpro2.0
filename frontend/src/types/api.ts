export type RiskLevel = "LOW" | "MEDIUM" | "HIGH";
export type ResponseMode = "ORIGINAL" | "MODIFIED" | "DECOY";
export type AlertSeverity = "LOW" | "MEDIUM" | "HIGH";
export type AlertStatus = "OPEN" | "INVESTIGATING" | "RESOLVED" | "DISMISSED";

export interface SystemUser {
  id: number;
  user_id?: string;
  username: string;
  full_name?: string;
  email?: string | null;
  role: string;
  department: string;
  device?: string;
  location?: string;
  status?: string;
  account_status?: string;
  mfa_enabled?: boolean;
  must_change_password?: boolean;
  sensitivity_ceiling?: number;
  resource_scope?: string;
  containment_state?: "NORMAL" | "SANDBOXED" | "BLOCKED";
  blocked_reason?: string | null;
  blocked_at?: string | null;
  unblocked_by?: string | null;
  unblocked_at?: string | null;
  unblock_category?: string | null;
  unblock_reason?: string | null;
  unblock_safety_score?: number | null;
  created_at?: string;
  last_login?: string;
}

export interface LoginLocation {
  event_id: number;
  username: string;
  latitude: number;
  longitude: number;
  accuracy_meters: number;
  captured_at: string;
  source: string;
  suspicious: boolean;
  alert_id: number | null;
}

export interface UserCreateInput {
  username: string;
  full_name: string;
  email?: string;
  role: string;
  department: string;
  device: string;
  location: string;
  mfa_required: boolean;
  sensitivity_ceiling: number;
  resource_scope: string;
}

export interface UserUpdateInput {
  full_name?: string;
  email?: string | null;
  role?: string;
  department?: string;
  device?: string;
  location?: string;
  account_status?: "ACTIVE" | "DISABLED";
  must_change_password?: boolean;
  sensitivity_ceiling?: number;
  resource_scope?: string;
}

export interface ProtectedFile {
  id: number;
  filename: string;
  owner_department: string;
  sensitivity: number;
  file_type: string;
  is_protected?: boolean;
  access_scope?: string;
  status?: string;
  modified_count?: number;
  decoy_count?: number;
}

export interface SecurityAlert {
  id: number;
  alert_type: string;
  trace_id: string;
  username: string;
  original_filename: string;
  generated_filename: string;
  detected_at: string;
  severity: AlertSeverity;
  status: AlertStatus;
}

export interface SandboxActivityEntry {
  id: number;
  username: string;
  event_type: string;
  target_resource: string | null;
  detail: string | null;
  suspicious: boolean;
  severity: AlertSeverity;
  source_ip: string | null;
  created_at: string;
}

export interface AlertStatusHistoryEntry {
  audit_id: number;
  timestamp: string;
  actor: string;
  detail: string;
}

export interface AccessEvent {
  id?: number;
  username?: string;
  device?: string;
  filename: string;
  timestamp: string;
  request_id?: string;
  status?: string;
  outcome?: string;
  risk_score?: number;
  risk_level?: RiskLevel;
  trust_value?: number;
  effective_risk?: number;
  baseline_decision?: string;
  policy_name?: string;
  policy_reason?: string;
  response_mode?: ResponseMode;
  trace_id?: string;
  feature_snapshot?: {
    scores?: Record<string, number>;
    availability?: Record<string, boolean>;
    history_count?: number;
    first_access_to_resource?: boolean;
    context?: {
      timezone_name?: string | null;
      timezone_source?: string | null;
      local_hour?: number | null;
    };
    model?: {
      status?: "TRAINED" | "TRAINED_STALE" | "INSUFFICIENT_BASELINE" | "UNAVAILABLE";
      algorithm?: string;
      model_version?: string | null;
      eligible_event_count?: number;
      trained_event_count?: number;
      feature_schema?: string[];
    };
  };
}

export interface TrustRecord {
  username: string;
  trust_value: number;
  last_risk_score: number;
  updated_at: string;
}

export type AnalystFeedbackType = "MANUAL_SUSPICIOUS" | "MANUAL_NORMAL" | "TRACE_DETECTED";

export interface FeedbackRecord {
  id: number;
  event_id: number | null;
  username: string;
  feedback_type: AnalystFeedbackType;
  feedback_score: number;
  trace_id?: string | null;
  details?: string | null;
  created_at: string;
}

export interface SystemStats {
  users: number;
  files: number;
  access_requests: number;
  open_alerts: number;
  risk: { low: number; medium: number; high: number };
  responses: { original: number; modified: number; decoy: number };
}

export interface TraceCheckResult {
  detected: boolean;
  message?: string;
  alerts?: SecurityAlert[];
}

export interface TraceRecord {
  id: number;
  trace_id: string;
  request_id?: string;
  username: string;
  original_filename: string;
  generated_filename: string;
  response_mode: ResponseMode;
  timestamp: string;
}

export interface AuditEntry {
  id: number;
  timestamp: string;
  actor: string;
  action: string;
  target?: string;
  detail?: string;
  status: string;
}

// Response headers returned on a successful /files/access download.
export interface FileAccessHeaders {
  riskScore: number;
  effectiveRisk: number;
  trust: number;
  riskLevel: RiskLevel;
  responseMode: ResponseMode;
  traceId?: string;
}

export interface SimulationStage {
  name: string;
  status: "PASS" | "WARN" | "BLOCK" | "TRAP" | "SKIP";
  detail: string;
}

export interface LiveSimulationScenario {
  id: string;
  title: string;
  subtitle: string;
  category: string;
  user_context: {
    username: string;
    role: string;
    department: string;
    device: string;
    location: string;
    target_file: string;
    file_sensitivity: number;
    unblock_safety_score?: number;
  };
  stages: SimulationStage[];
  metrics: {
    raw_risk: number;
    anomaly_score: number;
    trust_score: number;
    effective_risk: number;
    unblock_multiplier: number;
    decision: string;
  };
  preview: string;
  summary: string;
}

export interface TimedFileRequest {
  request_uuid: string;
  username: string;
  user_department: string;
  filename: string;
  file_department: string;
  cross_department: boolean;
  status: "PENDING_ADMIN" | "APPROVED" | "DENIED" | "TIMED_OUT_RESOLVED";
  approval_timeout_seconds: number;
  created_at: string;
  expires_at: string;
  remaining_seconds: number;
  resolved_at?: string | null;
  resolved_by?: string | null;
  admin_note?: string | null;
  downloaded: boolean;
  risk_score?: number;
  effective_risk?: number;
  trust_score?: number;
  response_mode?: string | null;
  trace_id?: string | null;
}

export interface FilePreApproval {
  pre_approval_uuid: string;
  username: string;
  filename: string;
  approved_by: string;
  note: string | null;
  status: "ACTIVE" | "USED" | "REVOKED";
  created_at: string;
  used_at: string | null;
}
