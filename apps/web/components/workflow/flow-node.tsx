"use client";

import { memo } from "react";
import { Handle, Position, type NodeProps } from "reactflow";
import { NODE_META } from "@/components/workflow/node-meta";
import type { NodeType } from "@/lib/types";
import { cn } from "@/lib/utils";

export interface FlowNodeData {
  type: NodeType;
  label: string;
  config: Record<string, unknown>;
  status?: "pending" | "running" | "succeeded" | "failed" | "skipped";
}

const STATUS_RING: Record<string, string> = {
  running: "ring-2 ring-warning animate-pulse",
  succeeded: "ring-2 ring-success",
  failed: "ring-2 ring-destructive",
  skipped: "ring-2 ring-white/20 opacity-50",
};

function FlowNodeComponent({ data, selected }: NodeProps<FlowNodeData>) {
  const meta = NODE_META[data.type];
  const Icon = meta.icon;
  const configPreview = Object.keys(data.config ?? {}).length;

  return (
    <div
      className={cn(
        "min-w-48 rounded-xl glass-strong px-3.5 py-3 shadow-lg transition-all",
        selected && "ring-2 ring-primary",
        data.status && STATUS_RING[data.status]
      )}
    >
      <Handle type="target" position={Position.Left} className="!size-2.5 !border-2 !border-background" style={{ background: meta.color }} />
      <div className="flex items-center gap-2.5">
        <div className="flex size-7 shrink-0 items-center justify-center rounded-lg" style={{ background: `${meta.color}22`, color: meta.color }}>
          <Icon className="size-3.5" />
        </div>
        <div className="min-w-0 flex-1">
          <p className="truncate text-xs font-semibold">{data.label}</p>
          <p className="text-[10px] uppercase tracking-wide text-muted-foreground">{meta.label}</p>
        </div>
      </div>
      {configPreview > 0 && (
        <p className="mt-2 truncate rounded bg-black/30 px-1.5 py-1 font-mono text-[10px] text-muted-foreground">
          {configPreview} config key{configPreview > 1 ? "s" : ""}
        </p>
      )}
      <Handle type="source" position={Position.Right} className="!size-2.5 !border-2 !border-background" style={{ background: meta.color }} />
    </div>
  );
}

export const FlowNode = memo(FlowNodeComponent);
