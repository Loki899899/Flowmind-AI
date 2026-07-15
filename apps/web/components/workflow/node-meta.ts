import {
  Zap,
  Webhook,
  Sparkles,
  GitBranch,
  Wrench,
  Database,
  Mail,
  MessageSquare,
  UserCheck,
  Repeat,
  Clock,
  FlagTriangleRight,
  type LucideIcon,
} from "lucide-react";
import type { NodeType } from "@/lib/types";

export interface NodeMeta {
  type: NodeType;
  label: string;
  icon: LucideIcon;
  color: string;
  description: string;
  defaultConfig: Record<string, unknown>;
}

export const NODE_META: Record<NodeType, NodeMeta> = {
  trigger: {
    type: "trigger",
    label: "Trigger",
    icon: Zap,
    color: "#f59e0b",
    description: "Manual or scheduled entry point",
    defaultConfig: {},
  },
  webhook: {
    type: "webhook",
    label: "Webhook",
    icon: Webhook,
    color: "#f59e0b",
    description: "Inbound HTTP event trigger",
    defaultConfig: {},
  },
  llm: {
    type: "llm",
    label: "LLM",
    icon: Sparkles,
    color: "#e4007a",
    description: "Runs the full multi-agent pipeline",
    defaultConfig: { input_template: "{{input.text}}", max_retries: 2 },
  },
  condition: {
    type: "condition",
    label: "Condition",
    icon: GitBranch,
    color: "#a855f7",
    description: "Branch on a field comparison",
    defaultConfig: { condition: { field: "input.payload.amount", op: "gt", value: 100 } },
  },
  tool: {
    type: "tool",
    label: "Tool",
    icon: Wrench,
    color: "#38bdf8",
    description: "Call a registered tool directly",
    defaultConfig: { tool_key: "create_ticket", arguments: {} },
  },
  database: {
    type: "database",
    label: "Database",
    icon: Database,
    color: "#38bdf8",
    description: "Query an internal data source",
    defaultConfig: { query: "SELECT * FROM accounts LIMIT 10" },
  },
  email: {
    type: "email",
    label: "Email",
    icon: Mail,
    color: "#22c55e",
    description: "Send an email via the connected provider",
    defaultConfig: { arguments: { to: "{{input.payload.email}}", subject: "Update", body: "Hi there" } },
  },
  slack: {
    type: "slack",
    label: "Slack",
    icon: MessageSquare,
    color: "#22c55e",
    description: "Post a channel notification",
    defaultConfig: { channel: "#support", message: "Workflow update" },
  },
  human_approval: {
    type: "human_approval",
    label: "Human Approval",
    icon: UserCheck,
    color: "#f472b6",
    description: "Pause until a person approves",
    defaultConfig: {},
  },
  loop: {
    type: "loop",
    label: "Loop",
    icon: Repeat,
    color: "#818cf8",
    description: "Iterate over a list in context",
    defaultConfig: { items_path: "input.payload.items" },
  },
  delay: {
    type: "delay",
    label: "Delay",
    icon: Clock,
    color: "#818cf8",
    description: "Wait before continuing",
    defaultConfig: { seconds: 5 },
  },
  output: {
    type: "output",
    label: "Output",
    icon: FlagTriangleRight,
    color: "#8b8b96",
    description: "Terminal node — captures final payload",
    defaultConfig: {},
  },
};

export const NODE_TYPE_LIST = Object.values(NODE_META);
