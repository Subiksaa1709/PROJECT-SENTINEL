export type ServiceStatus = "HEALTHY" | "WARNING" | "CRITICAL" | "DOWN";
export type SeverityLevel = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
export type IncidentStatus = "OPEN" | "INVESTIGATING" | "RECOVERING" | "RESOLVED" | "FAILED";
export type DataSourceType = "DEMONSTRATION" | "REAL_TELEMETRY";
export type RecoveryActionType = "RESTART_SERVICE" | "REDUCE_LOAD" | "RESTORE_SERVICE";

export interface ApiEnvelope<T> {
  success: boolean;
  message: string;
  data: T;
  timestamp: string;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  ai_provider: string;
  ai_model?: string | null;
  ai_base_url?: string | null;
  has_ai_api_key: boolean;
  preferences_json: Record<string, number | string | boolean>;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_at: string;
  user: UserProfile;
}

export interface ServiceRecord {
  id: string;
  user_id: string;
  service_key: string;
  name: string;
  description: string;
  environment: string;
  endpoint_url?: string | null;
  tier: string;
  dependencies_json: string[];
  status: ServiceStatus;
  cpu_usage: number;
  memory_usage: number;
  network_traffic_mbps: number;
  response_time_ms: number;
  availability_pct: number;
  data_source: DataSourceType;
  is_active: boolean;
  last_checked_at: string;
  created_at: string;
  updated_at: string;
}

export interface MetricSnapshot {
  id: string;
  service_id: string;
  service_name?: string;
  status: ServiceStatus;
  cpu_usage: number;
  memory_usage: number;
  network_traffic_mbps: number;
  response_time_ms: number;
  availability_pct: number;
  data_source: DataSourceType;
  metadata_json: Record<string, unknown>;
  recorded_at: string;
}

export interface OperationalLog {
  id: string;
  service_id?: string | null;
  level: "INFO" | "WARN" | "ERROR" | "CRITICAL";
  source: string;
  message: string;
  context_json: Record<string, unknown>;
  data_source: DataSourceType;
  logged_at: string;
}

export interface SystemEvent {
  id: string;
  service_id?: string | null;
  event_type: string;
  severity: string;
  title: string;
  details: string;
  payload_json: Record<string, unknown>;
  data_source: DataSourceType;
  occurred_at: string;
}

export interface AnomalyRecord {
  id: string;
  service_id: string;
  service_name?: string | null;
  metric_name: string;
  observed_value: string;
  expected_threshold: string;
  severity: SeverityLevel;
  issue_key: string;
  explanation: string;
  statistical_context: Record<string, unknown>;
  is_acknowledged: boolean;
  data_source: DataSourceType;
  detected_at: string;
}

export interface IncidentTimelineEntry {
  id: string;
  incident_id: string;
  event_type: string;
  actor: string;
  from_status?: string | null;
  to_status?: string | null;
  note: string;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface RootCauseRecord {
  id: string;
  incident_id: string;
  service_id: string;
  service_name?: string | null;
  incident_code?: string | null;
  detected_issue: string;
  probable_root_cause: string;
  is_confirmed: boolean;
  confidence_level: string;
  confidence_rationale: string;
  recommended_action: RecoveryActionType;
  supporting_evidence: Array<Record<string, unknown>>;
  analysis_source: string;
  created_at: string;
  updated_at: string;
}

export interface IncidentRecord {
  id: string;
  user_id: string;
  service_id: string;
  service_name?: string | null;
  incident_code: string;
  title: string;
  description: string;
  issue_key: string;
  severity: SeverityLevel;
  status: IncidentStatus;
  recommended_action: RecoveryActionType;
  confidence_level: string;
  occurrence_count: number;
  verification_outcome?: string | null;
  data_source: DataSourceType;
  created_at: string;
  updated_at: string;
  resolved_at?: string | null;
}

export interface IncidentDetail extends IncidentRecord {
  timeline: IncidentTimelineEntry[];
  root_causes: RootCauseRecord[];
}

export interface AIInsightRecord {
  id: string;
  service_id?: string | null;
  incident_id?: string | null;
  anomaly_id?: string | null;
  insight_type: string;
  title: string;
  summary: string;
  recommendations: string[];
  confidence_note: string;
  provider: string;
  model_name: string;
  is_demonstration: boolean;
  evidence_refs: Record<string, unknown>;
  created_at: string;
}

export interface RecoveryActionRecord {
  id: string;
  incident_id: string;
  service_id: string;
  service_name?: string | null;
  incident_code?: string | null;
  action_code: string;
  action_type: RecoveryActionType;
  title: string;
  description: string;
  is_simulated: boolean;
  requires_approval: boolean;
  approval_status: "PENDING_APPROVAL" | "APPROVED" | "REJECTED";
  execution_status: "PENDING_APPROVAL" | "APPROVED" | "EXECUTED" | "REJECTED" | "FAILED";
  requested_by: string;
  approved_by?: string | null;
  notes: string;
  result_summary: string;
  before_metrics: Record<string, unknown>;
  after_metrics: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  executed_at?: string | null;
}

export interface RecoveryHistoryRecord {
  id: string;
  recovery_action_id: string;
  incident_id: string;
  service_id: string;
  event_stage: string;
  actor: string;
  status_snapshot: string;
  summary: string;
  before_metrics: Record<string, unknown>;
  after_metrics: Record<string, unknown>;
  is_simulated: boolean;
  recorded_at: string;
}

export interface RecoveryVerificationRecord {
  id: string;
  recovery_action_id: string;
  incident_id: string;
  service_id: string;
  service_name?: string | null;
  outcome: "RECOVERY_SUCCESSFUL" | "RECOVERY_PARTIAL" | "RECOVERY_FAILED";
  service_status: ServiceStatus;
  checks_json: Record<string, unknown>;
  before_metrics: Record<string, unknown>;
  after_metrics: Record<string, unknown>;
  summary: string;
  is_simulated: boolean;
  verified_at: string;
}

export interface DashboardOverview {
  overall_status: string;
  total_services: number;
  status_counts: Record<ServiceStatus, number>;
  data_source_counts: Record<DataSourceType, number>;
  averages: {
    cpu_usage: number;
    memory_usage: number;
    response_time_ms: number;
    availability_pct: number;
  };
  counters: {
    active_incidents: number;
    total_incidents: number;
    resolved_incidents: number;
    unacknowledged_anomalies: number;
    pending_recoveries: number;
  };
  services: Array<{
    id: string;
    service_key: string;
    name: string;
    status: ServiceStatus;
    cpu_usage: number;
    memory_usage: number;
    network_traffic_mbps: number;
    response_time_ms: number;
    availability_pct: number;
    data_source: DataSourceType;
    last_checked_at: string;
  }>;
  active_incidents: Array<{
    id: string;
    incident_code: string;
    title: string;
    severity: SeverityLevel;
    status: IncidentStatus;
    service_id: string;
    service_name: string;
    recommended_action: string;
    data_source: DataSourceType;
    created_at: string;
  }>;
  metric_series: Array<{
    id: string;
    service_id: string;
    service_name: string;
    cpu_usage: number;
    memory_usage: number;
    network_traffic_mbps: number;
    response_time_ms: number;
    status: ServiceStatus;
    data_source: DataSourceType;
    recorded_at: string;
  }>;
  recent_events: SystemEvent[];
  latest_insight?: {
    id: string;
    title: string;
    summary: string;
    is_demonstration: boolean;
    provider: string;
    created_at: string;
  } | null;
}

export interface ReportSummary {
  totals: {
    services: number;
    incidents: number;
    anomalies: number;
    simulated_recoveries: number;
    verifications: number;
    ai_insights: number;
  };
  mttr_minutes: number;
  recovery_success_rate_pct: number;
  incidents_by_severity: Record<string, number>;
  incidents_by_status: Record<string, number>;
  service_breakdown: Array<{
    service_id: string;
    name: string;
    status: ServiceStatus;
    data_source: DataSourceType;
    cpu_usage: number;
    memory_usage: number;
    response_time_ms: number;
    availability_pct: number;
    incident_count: number;
  }>;
  recent_incidents: Array<{
    incident_code: string;
    title: string;
    service_name: string;
    severity: SeverityLevel;
    status: IncidentStatus;
    verification_outcome?: string | null;
    data_source: DataSourceType;
    created_at: string;
    resolved_at?: string | null;
  }>;
}
