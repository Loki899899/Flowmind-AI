import { useAuthStore } from "@/stores/auth-store";
import type {
  AnalyticsOverview,
  AuditLogItem,
  CatalogEntry,
  DashboardMetrics,
  EventItem,
  Evaluation,
  EvaluationSummary,
  Execution,
  ExecutionDetail,
  Integration,
  KnowledgeDocument,
  KnowledgeDocumentDetail,
  MeResponse,
  Page,
  Prompt,
  PromptDetail,
  RetrievedChunk,
  ToolDefinition,
  Workflow,
  WorkflowDetail,
  WorkspaceMember,
  WorkspaceSettings,
} from "@/lib/types";

const API_BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000") + "/api";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function authHeaders(extra?: HeadersInit): HeadersInit {
  const { accessToken, activeWorkspaceId } = useAuthStore.getState();
  const headers: Record<string, string> = { ...(extra as Record<string, string>) };
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;
  if (activeWorkspaceId) headers["X-Workspace-Id"] = activeWorkspaceId;
  return headers;
}

// Dedupes concurrent refresh attempts: if five requests 401 at once, only
// one hits /auth/refresh — the rest await the same in-flight promise.
let refreshPromise: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const { refreshToken } = useAuthStore.getState();
  if (!refreshToken) return null;
  if (!refreshPromise) {
    refreshPromise = fetch(`${API_BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    })
      .then(async (res) => {
        if (!res.ok) return null;
        const data = await res.json();
        useAuthStore.getState().setSession(data.access_token, data.refresh_token);
        return data.access_token as string;
      })
      .catch(() => null)
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

async function request<T>(path: string, init?: RequestInit, _retried = false): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(init?.headers),
    },
  });
  if (res.status === 401 && !_retried && path !== "/auth/refresh" && path !== "/auth/login" && path !== "/auth/register") {
    const newToken = await refreshAccessToken();
    if (newToken) {
      return request<T>(path, init, true);
    }
    useAuthStore.getState().logout();
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail ?? JSON.stringify(body);
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

const get = <T>(path: string) => request<T>(path);
const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: "POST", body: body !== undefined ? JSON.stringify(body) : undefined });
const patch = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: "PATCH", body: JSON.stringify(body) });
const put = <T>(path: string, body?: unknown) => request<T>(path, { method: "PUT", body: JSON.stringify(body) });
const del = <T>(path: string) => request<T>(path, { method: "DELETE" });

export const api = {
  auth: {
    login: (email: string, password: string) =>
      post<{ access_token: string; refresh_token: string }>("/auth/login", { email, password }),
    register: (payload: { email: string; password: string; full_name: string; workspace_name: string }) =>
      post<{ access_token: string; refresh_token: string }>("/auth/register", payload),
    me: () => get<MeResponse>("/auth/me"),
    logout: (refreshToken: string) => post<void>("/auth/logout", { refresh_token: refreshToken }),
    forgotPassword: (email: string) => post<{ message: string }>("/auth/forgot-password", { email }),
    resetPassword: (token: string, newPassword: string) =>
      post<{ message: string }>("/auth/reset-password", { token, new_password: newPassword }),
  },
  workspaces: {
    members: (workspaceId: string) => get<WorkspaceMember[]>(`/workspaces/${workspaceId}/members`),
    addMember: (workspaceId: string, payload: { email: string; role: string }) =>
      post<WorkspaceMember>(`/workspaces/${workspaceId}/members`, payload),
    updateMemberRole: (workspaceId: string, memberId: string, role: string) =>
      patch<WorkspaceMember>(`/workspaces/${workspaceId}/members/${memberId}`, { role }),
    removeMember: (workspaceId: string, memberId: string) =>
      del<void>(`/workspaces/${workspaceId}/members/${memberId}`),
  },
  integrations: {
    catalog: () => get<Record<string, CatalogEntry>>("/integrations/catalog"),
    list: () => get<Integration[]>("/integrations"),
    create: (payload: { provider: string; name: string; config?: Record<string, unknown> }) =>
      post<Integration>("/integrations", payload),
    connect: (id: string) => post<Integration>(`/integrations/${id}/connect`),
    disconnect: (id: string) => post<Integration>(`/integrations/${id}/disconnect`),
    test: (id: string) => post<{ success: boolean; latency_ms: number; message: string }>(`/integrations/${id}/test`),
    remove: (id: string) => del<void>(`/integrations/${id}`),
  },
  workflows: {
    list: (params: { search?: string; status?: string; page?: number } = {}) => {
      const qs = new URLSearchParams();
      if (params.search) qs.set("search", params.search);
      if (params.status) qs.set("status", params.status);
      if (params.page) qs.set("page", String(params.page));
      return get<Page<Workflow>>(`/workflows?${qs.toString()}`);
    },
    get: (id: string) => get<WorkflowDetail>(`/workflows/${id}`),
    create: (payload: { name: string; description?: string; trigger_type?: string; tags?: string[] }) =>
      post<WorkflowDetail>("/workflows", payload),
    update: (id: string, payload: Partial<{ name: string; description: string; status: string; trigger_type: string; tags: string[] }>) =>
      patch<Workflow>(`/workflows/${id}`, payload),
    remove: (id: string) => del<void>(`/workflows/${id}`),
    saveGraph: (
      id: string,
      payload: {
        nodes: Array<{ node_key: string; type: string; label: string; position_x: number; position_y: number; config: Record<string, unknown> }>;
        edges: Array<{ source_node_key: string; target_node_key: string; label?: string | null; condition?: Record<string, unknown> | null }>;
        viewport: Record<string, unknown>;
      }
    ) => put<WorkflowDetail>(`/workflows/${id}/graph`, payload),
    run: (id: string, payload: { input_text: string; input_payload?: Record<string, unknown> }) =>
      post<{ execution_id: string; status: string }>(`/workflows/${id}/run`, payload),
    export: (id: string) => get<Record<string, unknown>>(`/workflows/${id}/export`),
    import: (payload: Record<string, unknown>) => post<WorkflowDetail>("/workflows/import", payload),
  },
  executions: {
    list: (params: { workflow_id?: string; status?: string; page?: number } = {}) => {
      const qs = new URLSearchParams();
      if (params.workflow_id) qs.set("workflow_id", params.workflow_id);
      if (params.status) qs.set("status_filter", params.status);
      if (params.page) qs.set("page", String(params.page));
      return get<Page<Execution>>(`/executions?${qs.toString()}`);
    },
    get: (id: string) => get<ExecutionDetail>(`/executions/${id}`),
    approve: (id: string, nodeKey: string) => post<ExecutionDetail>(`/executions/${id}/approve?node_key=${encodeURIComponent(nodeKey)}`),
    retry: (id: string) => post<{ execution_id: string; status: string }>(`/executions/${id}/retry`),
    cancel: (id: string) => post<Execution>(`/executions/${id}/cancel`),
    streamUrl: (id: string) => `${API_BASE}/executions/${id}/stream`,
  },
  events: {
    list: (params: { type?: string; page?: number } = {}) => {
      const qs = new URLSearchParams();
      if (params.type) qs.set("type_filter", params.type);
      if (params.page) qs.set("page", String(params.page));
      return get<Page<EventItem>>(`/events?${qs.toString()}`);
    },
  },
  auditLogs: {
    list: (page = 1) => get<Page<AuditLogItem>>(`/audit-logs?page=${page}`),
  },
  prompts: {
    list: (agentRole?: string) => get<Prompt[]>(`/prompts${agentRole ? `?agent_role=${agentRole}` : ""}`),
    get: (id: string) => get<PromptDetail>(`/prompts/${id}`),
    create: (payload: { name: string; description?: string; agent_role?: string; tags?: string[]; content: string }) =>
      post<PromptDetail>("/prompts", payload),
    addVersion: (id: string, payload: { content: string; change_note?: string }) =>
      post<PromptDetail>(`/prompts/${id}/versions`, payload),
    rollback: (id: string, versionId: string) => post<PromptDetail>(`/prompts/${id}/rollback`, { version_id: versionId }),
    diff: (id: string, fromVersion: number, toVersion: number) =>
      get<{ from_version: number; to_version: number; diff: string }>(
        `/prompts/${id}/diff?from_version=${fromVersion}&to_version=${toVersion}`
      ),
  },
  knowledge: {
    list: () => get<KnowledgeDocument[]>("/knowledge/documents"),
    get: (id: string) => get<KnowledgeDocumentDetail>(`/knowledge/documents/${id}`),
    create: (payload: { title: string; content: string; tags?: string[] }) =>
      post<KnowledgeDocument>("/knowledge/documents", payload),
    remove: (id: string) => del<void>(`/knowledge/documents/${id}`),
    search: (query: string, topK = 5) =>
      post<{ query: string; results: RetrievedChunk[] }>("/knowledge/search", { query, top_k: topK }),
  },
  tools: {
    list: () => get<ToolDefinition[]>("/tools"),
    invoke: (key: string, args: Record<string, unknown>) =>
      post<{ result: Record<string, unknown>; latency_ms: number }>(`/tools/${key}/invoke`, { arguments: args }),
  },
  evaluations: {
    list: (page = 1) => get<Page<Evaluation>>(`/evaluations?page=${page}`),
    summary: () => get<EvaluationSummary>("/evaluations/summary"),
  },
  analytics: {
    dashboard: () => get<DashboardMetrics>("/analytics/dashboard"),
    overview: (days = 14) => get<AnalyticsOverview>(`/analytics/overview?days=${days}`),
  },
  settings: {
    get: () => get<WorkspaceSettings>("/settings"),
    update: (payload: Partial<WorkspaceSettings>) => patch<WorkspaceSettings>("/settings", payload),
  },
};

export interface SSEEvent {
  event: string;
  data: string;
}

/** Manual SSE reader (not the native EventSource) because the stream needs an
 * Authorization + X-Workspace-Id header, which EventSource cannot send. */
export async function* streamSSE(url: string, signal?: AbortSignal): AsyncGenerator<SSEEvent> {
  const res = await fetch(url, { headers: authHeaders(), signal });
  if (!res.body) return;
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() ?? "";
    for (const chunk of chunks) {
      const lines = chunk.split("\n");
      let event = "message";
      const dataLines: string[] = [];
      for (const line of lines) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
      }
      if (dataLines.length) yield { event, data: dataLines.join("\n") };
    }
  }
}
