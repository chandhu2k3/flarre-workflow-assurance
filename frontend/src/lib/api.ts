import type {
  AuditResponse,
  AuditIntegrity,
  FindingDetail,
  FindingListItem,
  MetaResponse,
  OverviewResponse,
  ReviewActionName,
  SimulationResponse,
  TimelineEvent,
  WorkflowDetailResponse,
  WorkflowSummary,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? "/api/v1";
const DEMO_TOKEN = (import.meta.env.VITE_DEMO_TOKEN as string | undefined) ?? "flarre-demo-2026";

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;

  constructor(message: string, status: number, code = "request_failed", details: unknown = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

interface RequestOptions {
  method?: "GET" | "POST";
  body?: unknown;
  reviewerId?: string;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = {
    "X-Demo-Token": DEMO_TOKEN,
    Accept: "application/json",
  };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (options.reviewerId) headers["X-Reviewer-Id"] = options.reviewerId;

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method: options.method ?? "GET",
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError(
      "Cannot reach the assurance API. Confirm the backend is running on port 8000.",
      0,
      "network_error",
    );
  }

  let payload: unknown = null;
  const text = await response.text();
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = null;
    }
  }
  if (!response.ok) {
    const detail = (payload as { detail?: unknown } | null)?.detail;
    let message = `Request failed with status ${response.status}.`;
    let code = "request_failed";
    let details: unknown = null;
    if (typeof detail === "string") {
      message = detail;
    } else if (detail && typeof detail === "object") {
      const obj = detail as Record<string, unknown>;
      if (typeof obj.message === "string") message = obj.message;
      if (typeof obj.code === "string") code = obj.code;
      details = obj.details ?? obj.errors ?? null;
    }
    throw new ApiError(message, response.status, code, details);
  }
  return payload as T;
}

function queryString(params: Record<string, string | number | undefined | null>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  });
  const text = search.toString();
  return text ? `?${text}` : "";
}

export const api = {
  getMeta: () => request<MetaResponse>("/meta"),
  getOverview: () => request<OverviewResponse>("/overview"),
  listWorkflows: (params: { assurance_status?: string; q?: string; limit?: number } = {}) =>
    request<{ items: WorkflowSummary[]; total: number; limit: number; offset: number }>(
      `/workflows${queryString(params)}`,
    ),
  simulate: (scenarioCode: string) =>
    request<SimulationResponse>("/simulations", { method: "POST", body: { scenario_code: scenarioCode } }),
  getWorkflow: (workflowId: string) => request<WorkflowDetailResponse>(`/workflows/${workflowId}`),
  getTimeline: (workflowId: string) =>
    request<{ workflow_id: string; workflow_ref: string; events: TimelineEvent[] }>(`/workflows/${workflowId}/timeline`),
  evaluateWorkflow: (workflowId: string, force = false) =>
    request<{ workflow: WorkflowSummary; evaluation: WorkflowSummary["evaluation"]; message: string }>(
      `/workflows/${workflowId}/evaluate${force ? "?force=true" : ""}`,
      { method: "POST" },
    ),
  getWorkflowReport: (workflowId: string) => request<Record<string, unknown>>(`/workflows/${workflowId}/report`),
  listFindings: (params: { status?: string; severity?: string; workflow_id?: string; limit?: number } = {}) =>
    request<{ items: FindingListItem[]; total: number; limit: number }>(`/findings${queryString(params)}`),
  getFinding: (findingId: string) => request<FindingDetail>(`/findings/${findingId}`),
  reviewFinding: (
    findingId: string,
    reviewerId: string,
    action: ReviewActionName,
    notes?: string,
  ) =>
    request<FindingDetail>(`/findings/${findingId}/review`, {
      method: "POST",
      reviewerId,
      body: { action, notes: notes?.trim() ? notes.trim() : undefined },
    }),
  getAudit: (params: { workflow_id?: string; limit?: number } = {}) =>
    request<AuditResponse>(`/audit${queryString(params)}`),
  verifyAudit: () => request<AuditIntegrity>("/audit/verify"),
};
