/**
 * Canonical TypeScript contracts mirroring FlowMind AI's REST API responses
 * (see apps/api/app/schemas/*.py for the Pydantic source of truth).
 *
 * apps/web/lib/types.ts currently keeps its own copy of these rather than
 * importing from this package, so the web app can build independently
 * without a workspace-linking step. Treat this file as the spec to sync
 * against when the API schema changes; a future client (mobile, CLI) should
 * import from here directly instead of duplicating.
 */

export interface User {
  id: string;
  email: string;
  full_name: string;
  avatar_url: string | null;
  is_superuser: boolean;
}

export interface Workspace {
  id: string;
  name: string;
  slug: string;
  logo_url: string | null;
  plan: string;
  role: string | null;
}

export interface MeResponse {
  user: User;
  workspaces: Workspace[];
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export type IntegrationStatus = "disconnected" | "connecting" | "connected" | "error";

export interface Integration {
  id: string;
  provider: string;
  name: string;
  status: IntegrationStatus;
  config: Record<string, unknown>;
  supported_tools: string[];
  webhook_url: string | null;
  last_connected_at: string | null;
  last_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface CatalogEntry {
  name: string;
  description: string;
  supported_tools: string[];
}

export type NodeType =
  | "trigger"
  | "webhook"
  | "llm"
  | "condition"
  | "tool"
  | "database"
  | "email"
  | "slack"
  | "human_approval"
  | "loop"
  | "delay"
  | "output";

export interface WorkflowNodeData {
  id: string;
  node_key: string;
  type: NodeType;
  label: string;
  position_x: number;
  position_y: number;
  config: Record<string, unknown>;
}

export interface WorkflowEdgeData {
  id: string;
  source_node_key: string;
  target_node_key: string;
  source_handle: string | null;
  target_handle: string | null;
  label: string | null;
  condition: Record<string, unknown> | null;
}

export type WorkflowStatus = "draft" | "active" | "paused" | "archived";

export interface Workflow {
  id: string;
  name: string;
  description: string | null;
  status: WorkflowStatus;
  trigger_type: string;
  version: number;
  tags: string[];
  viewport: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface WorkflowDetail extends Workflow {
  nodes: WorkflowNodeData[];
  edges: WorkflowEdgeData[];
}

export type ExecutionStatus =
  | "queued"
  | "running"
  | "succeeded"
  | "failed"
  | "cancelled"
  | "waiting_approval";

export type StepStatus = "pending" | "running" | "succeeded" | "failed" | "skipped" | "retrying";

export interface ExecutionStep {
  id: string;
  node_key: string | null;
  agent_role: string | null;
  step_type: string;
  name: string;
  status: StepStatus;
  input_data: Record<string, unknown> | null;
  output_data: Record<string, unknown> | null;
  error: string | null;
  latency_ms: number | null;
  tokens_used: number;
  retry_count: number;
  sequence: number;
  started_at: string | null;
  finished_at: string | null;
}

export interface Execution {
  id: string;
  workflow_id: string;
  triggered_by: string;
  status: ExecutionStatus;
  input_payload: Record<string, unknown>;
  output_payload: Record<string, unknown> | null;
  error: string | null;
  latency_ms: number | null;
  tokens_used: number;
  cost_usd: number;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
}

export interface ExecutionDetail extends Execution {
  steps: ExecutionStep[];
}

export interface PromptVersion {
  id: string;
  version_number: number;
  content: string;
  change_note: string | null;
  created_at: string;
}

export interface Prompt {
  id: string;
  name: string;
  description: string | null;
  agent_role: string | null;
  tags: string[];
  current_version_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface PromptDetail extends Prompt {
  versions: PromptVersion[];
}

export interface EventItem {
  id: string;
  type: string;
  source: string;
  entity_type: string | null;
  entity_id: string | null;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface KnowledgeDocument {
  id: string;
  title: string;
  source_path: string;
  tags: string[];
  chunk_count: number;
  indexed: boolean;
  created_at: string;
}

export interface KnowledgeDocumentDetail extends KnowledgeDocument {
  raw_content: string;
}

export interface RetrievedChunk {
  document_id: string;
  document_title: string;
  chunk_text: string;
  similarity: number;
}

export interface ToolDefinition {
  key: string;
  name: string;
  description: string;
  category: string;
  integration_provider: string | null;
  parameters_schema: Record<string, unknown>;
  returns_schema: Record<string, unknown>;
}

export interface Evaluation {
  id: string;
  execution_step_id: string;
  groundedness: number;
  relevance: number;
  faithfulness: number;
  tool_accuracy: number;
  confidence: number;
  latency_ms: number;
  estimated_cost_usd: number;
  model: string;
  notes: string | null;
  created_at: string;
}

export interface EvaluationSummary {
  count: number;
  avg_groundedness: number;
  avg_relevance: number;
  avg_faithfulness: number;
  avg_tool_accuracy: number;
  avg_confidence: number;
  avg_latency_ms: number;
  total_cost_usd: number;
}

export interface DashboardMetrics {
  workflow_count: number;
  events_today: number;
  tokens_consumed_today: number;
  avg_latency_ms: number;
  active_integrations: number;
  success_rate: number;
}

export interface TimeseriesPoint {
  label: string;
  value: number;
}

export interface AnalyticsOverview {
  executions_over_time: TimeseriesPoint[];
  model_usage: TimeseriesPoint[];
  latency_by_day: TimeseriesPoint[];
  success_rate_by_day: TimeseriesPoint[];
  tool_usage: TimeseriesPoint[];
  top_integrations: TimeseriesPoint[];
}

export interface WorkspaceSettings {
  llm_provider: string;
  chat_model: string;
  embedding_model: string;
  mock_llm: boolean;
  max_retries: number;
  memory_window: number;
}

export interface AuditLogItem {
  id: string;
  actor_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  created_at: string;
}
