import axios, { AxiosError } from "axios";
import type {
  AIInsightRecord,
  AnomalyRecord,
  ApiEnvelope,
  AuthResponse,
  DashboardOverview,
  IncidentDetail,
  IncidentRecord,
  IncidentTimelineEntry,
  MetricSnapshot,
  OperationalLog,
  RecoveryActionRecord,
  RecoveryActionType,
  RecoveryHistoryRecord,
  RecoveryVerificationRecord,
  ReportSummary,
  RootCauseRecord,
  ServiceRecord,
  SystemEvent,
  UserProfile,
} from "@/types/sentinel";

const TOKEN_STORAGE_KEY = "sentinel_access_token";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 25000,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<{ error?: { message?: string }; detail?: string }>) => {
    if (error.response?.status === 401) {
      const reqUrl = error.config?.url || "";
      if (!reqUrl.includes("/api/auth/login") && !reqUrl.includes("/api/auth/register")) {
        setStoredToken(null);
        window.dispatchEvent(new Event("sentinel:unauthorized"));
      }
    }
    return Promise.reject(error);
  }
);

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as
      | { error?: { message?: string }; detail?: string; message?: string }
      | undefined;
    if (data?.error?.message) return data.error.message;
    if (typeof data?.detail === "string") return data.detail;
    if (data?.message) return data.message;
    if (err.message) return err.message;
  }
  if (err instanceof Error) return err.message;
  return "An unexpected API communication error occurred.";
}

export const sentinelApi = {
  // Health
  health: async () => {
    const res = await apiClient.get<ApiEnvelope<Record<string, unknown>>>("/api/health");
    return res.data.data;
  },

  // Auth
  register: async (payload: {
    email: string;
    full_name: string;
    password: string;
    role?: string;
  }) => {
    const res = await apiClient.post<ApiEnvelope<AuthResponse>>("/api/auth/register", payload);
    return res.data.data;
  },
  login: async (payload: { email: string; password: string }) => {
    const res = await apiClient.post<ApiEnvelope<AuthResponse>>("/api/auth/login", payload);
    return res.data.data;
  },
  logout: async () => {
    const res = await apiClient.post<ApiEnvelope<{ revoked: boolean }>>("/api/auth/logout");
    return res.data.data;
  },
  me: async () => {
    const res = await apiClient.get<ApiEnvelope<UserProfile>>("/api/auth/me");
    return res.data.data;
  },

  // Dashboard
  getDashboardOverview: async () => {
    const res = await apiClient.get<ApiEnvelope<DashboardOverview>>("/api/dashboard/overview");
    return res.data.data;
  },

  // Services
  listServices: async (params?: { q?: string; status?: string; data_source?: string }) => {
    const res = await apiClient.get<ApiEnvelope<ServiceRecord[]>>("/api/services", { params });
    return res.data.data;
  },
  createService: async (payload: {
    service_key: string;
    name: string;
    description?: string;
    environment?: string;
    endpoint_url?: string;
    tier?: string;
    dependencies_json?: string[];
    data_source?: "DEMONSTRATION" | "REAL_TELEMETRY";
  }) => {
    const res = await apiClient.post<ApiEnvelope<ServiceRecord>>("/api/services", payload);
    return res.data.data;
  },
  deleteService: async (serviceId: string) => {
    const res = await apiClient.delete<ApiEnvelope<{ deleted: boolean }>>(`/api/services/${serviceId}`);
    return res.data.data;
  },

  // Monitoring
  listMetrics: async (params?: { service_id?: string; data_source?: string; limit?: number }) => {
    const res = await apiClient.get<ApiEnvelope<MetricSnapshot[]>>("/api/monitoring/metrics", {
      params,
    });
    return res.data.data;
  },
  runMonitoring: async (payload: {
    simulate_anomaly?: boolean;
    target_service_id?: string;
    overrides?: {
      status?: string;
      cpu_usage?: number;
      memory_usage?: number;
      response_time_ms?: number;
    };
  }) => {
    const res = await apiClient.post<ApiEnvelope<Record<string, unknown>>>("/api/monitoring/run", payload);
    return res.data.data;
  },
  ingestTelemetry: async (payload: {
    service_id: string;
    cpu_usage: number;
    memory_usage: number;
    network_traffic_mbps: number;
    response_time_ms: number;
    availability_pct: number;
    status?: string;
  }) => {
    const res = await apiClient.post<ApiEnvelope<Record<string, unknown>>>("/api/monitoring/ingest", payload);
    return res.data.data;
  },
  listLogs: async (params?: { service_id?: string; level?: string; q?: string; limit?: number }) => {
    const res = await apiClient.get<ApiEnvelope<OperationalLog[]>>("/api/monitoring/logs", { params });
    return res.data.data;
  },
  createLog: async (payload: {
    service_id?: string;
    level: string;
    source: string;
    message: string;
    data_source?: "DEMONSTRATION" | "REAL_TELEMETRY";
  }) => {
    const res = await apiClient.post<ApiEnvelope<OperationalLog>>("/api/monitoring/logs", payload);
    return res.data.data;
  },
  listEvents: async (params?: { service_id?: string; severity?: string; limit?: number }) => {
    const res = await apiClient.get<ApiEnvelope<SystemEvent[]>>("/api/monitoring/events", { params });
    return res.data.data;
  },

  // Anomalies
  listAnomalies: async (params?: {
    service_id?: string;
    severity?: string;
    acknowledged?: boolean;
    q?: string;
  }) => {
    const res = await apiClient.get<ApiEnvelope<AnomalyRecord[]>>("/api/anomalies", { params });
    return res.data.data;
  },
  acknowledgeAnomaly: async (anomalyId: string) => {
    const res = await apiClient.patch<ApiEnvelope<AnomalyRecord>>(
      `/api/anomalies/${anomalyId}/acknowledge`
    );
    return res.data.data;
  },

  // Incidents
  listIncidents: async (params?: {
    status?: string;
    severity?: string;
    service_id?: string;
    history_only?: boolean;
    q?: string;
  }) => {
    const res = await apiClient.get<ApiEnvelope<IncidentRecord[]>>("/api/incidents", { params });
    return res.data.data;
  },
  getIncidentDetail: async (incidentId: string) => {
    const res = await apiClient.get<ApiEnvelope<IncidentDetail>>(`/api/incidents/${incidentId}`);
    return res.data.data;
  },
  createIncident: async (payload: {
    service_id: string;
    title: string;
    description: string;
    severity: string;
    probable_root_cause?: string;
    recommended_action: RecoveryActionType;
  }) => {
    const res = await apiClient.post<ApiEnvelope<IncidentRecord>>("/api/incidents", payload);
    return res.data.data;
  },
  updateIncidentStatus: async (incidentId: string, payload: { status: string; note?: string }) => {
    const res = await apiClient.patch<ApiEnvelope<IncidentRecord>>(
      `/api/incidents/${incidentId}/status`,
      payload
    );
    return res.data.data;
  },
  addIncidentNote: async (incidentId: string, note: string) => {
    const res = await apiClient.post<ApiEnvelope<IncidentTimelineEntry>>(
      `/api/incidents/${incidentId}/notes`,
      { note }
    );
    return res.data.data;
  },

  // AI Insights
  listAiInsights: async (params?: { insight_type?: string; q?: string }) => {
    const res = await apiClient.get<ApiEnvelope<AIInsightRecord[]>>("/api/ai-insights", { params });
    return res.data.data;
  },
  generateAiInsight: async (payload: {
    insight_type: string;
    service_id?: string;
    incident_id?: string;
    anomaly_id?: string;
    custom_prompt?: string;
  }) => {
    const res = await apiClient.post<ApiEnvelope<AIInsightRecord>>(
      "/api/ai-insights/generate",
      payload
    );
    return res.data.data;
  },

  // Root Cause Analysis
  listRootCauses: async (params?: { service_id?: string; confidence_level?: string; q?: string }) => {
    const res = await apiClient.get<ApiEnvelope<RootCauseRecord[]>>("/api/root-cause", { params });
    return res.data.data;
  },
  confirmRootCause: async (rcaId: string) => {
    const res = await apiClient.patch<ApiEnvelope<RootCauseRecord>>(`/api/root-cause/${rcaId}/confirm`);
    return res.data.data;
  },

  // Recovery & Verification
  listRecoveryActions: async (params?: { status?: string; incident_id?: string }) => {
    const res = await apiClient.get<ApiEnvelope<RecoveryActionRecord[]>>("/api/recovery/actions", {
      params,
    });
    return res.data.data;
  },
  listRecoveryHistory: async () => {
    const res = await apiClient.get<ApiEnvelope<RecoveryHistoryRecord[]>>("/api/recovery/history");
    return res.data.data;
  },
  listVerifications: async () => {
    const res = await apiClient.get<ApiEnvelope<RecoveryVerificationRecord[]>>(
      "/api/recovery/verifications"
    );
    return res.data.data;
  },
  requestRecovery: async (
    incidentId: string,
    payload: { action_type?: RecoveryActionType; notes?: string }
  ) => {
    const res = await apiClient.post<ApiEnvelope<RecoveryActionRecord>>(
      `/api/recovery/${incidentId}/request`,
      payload
    );
    return res.data.data;
  },
  approveRecovery: async (recoveryId: string, payload: { approved: boolean; comment?: string }) => {
    const res = await apiClient.post<ApiEnvelope<RecoveryActionRecord>>(
      `/api/recovery/${recoveryId}/approve`,
      payload
    );
    return res.data.data;
  },
  executeRecovery: async (recoveryId: string) => {
    const res = await apiClient.post<ApiEnvelope<RecoveryActionRecord>>(
      `/api/recovery/${recoveryId}/execute`
    );
    return res.data.data;
  },
  verifyRecovery: async (recoveryId: string) => {
    const res = await apiClient.post<ApiEnvelope<RecoveryVerificationRecord>>(
      `/api/recovery/${recoveryId}/verify`
    );
    return res.data.data;
  },

  // Reports
  getReportSummary: async () => {
    const res = await apiClient.get<ApiEnvelope<ReportSummary>>("/api/reports/summary");
    return res.data.data;
  },
  downloadReportCsv: async (scope: "incidents" | "metrics" | "recovery") => {
    const res = await apiClient.get(`/api/reports/export`, {
      params: { scope },
      responseType: "blob",
    });
    const url = window.URL.createObjectURL(new Blob([res.data], { type: "text/csv" }));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", `sentinel-${scope}-report.csv`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },

  // Settings
  getSettings: async () => {
    const res = await apiClient.get<ApiEnvelope<UserProfile>>("/api/settings");
    return res.data.data;
  },
  updateSettings: async (payload: Record<string, unknown>) => {
    const res = await apiClient.patch<ApiEnvelope<UserProfile>>("/api/settings", payload);
    return res.data.data;
  },
};
