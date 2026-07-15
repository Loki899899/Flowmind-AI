"use client";

import { useState } from "react";
import { CheckCircle2, XCircle, Clock, SkipForward, Loader2, ChevronDown, Coins } from "lucide-react";
import type { ExecutionStep } from "@/lib/types";
import { JsonViewer } from "@/components/ui/json-viewer";
import { cn, formatMs } from "@/lib/utils";

const STATUS_ICON: Record<string, { icon: React.ElementType; className: string }> = {
  succeeded: { icon: CheckCircle2, className: "text-success" },
  failed: { icon: XCircle, className: "text-destructive" },
  running: { icon: Loader2, className: "text-warning animate-spin" },
  pending: { icon: Clock, className: "text-muted-foreground" },
  skipped: { icon: SkipForward, className: "text-muted-foreground" },
  retrying: { icon: Loader2, className: "text-warning animate-spin" },
};

function StepRow({ step }: { step: ExecutionStep }) {
  const [open, setOpen] = useState(false);
  const statusMeta = STATUS_ICON[step.status] ?? STATUS_ICON.pending;
  const StatusIcon = statusMeta.icon;

  return (
    <div className="border-b border-border/60 last:border-0">
      <button onClick={() => setOpen((o) => !o)} className="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-white/[0.02]">
        <StatusIcon className={cn("size-4 shrink-0", statusMeta.className)} />
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium">{step.name}</p>
          <p className="truncate text-[11px] text-muted-foreground">
            {step.node_key && <span className="font-mono">{step.node_key}</span>}
            {step.agent_role && <span> · {step.agent_role}</span>}
            {step.error && <span className="text-destructive"> · {step.error}</span>}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-3 text-[11px] text-muted-foreground">
          {step.tokens_used > 0 && (
            <span className="flex items-center gap-1">
              <Coins className="size-3" /> {step.tokens_used}
            </span>
          )}
          <span>{formatMs(step.latency_ms)}</span>
          {step.retry_count > 0 && <span className="text-warning">retry ×{step.retry_count}</span>}
          <ChevronDown className={cn("size-3.5 transition-transform", open && "rotate-180")} />
        </div>
      </button>
      {open && (
        <div className="grid grid-cols-1 gap-3 px-4 pb-4 md:grid-cols-2">
          <div>
            <p className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground/70">Input</p>
            <JsonViewer data={step.input_data} />
          </div>
          <div>
            <p className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground/70">Output</p>
            <JsonViewer data={step.output_data} />
          </div>
        </div>
      )}
    </div>
  );
}

export function ExecutionTimeline({ steps }: { steps: ExecutionStep[] }) {
  const sorted = [...steps].sort((a, b) => a.sequence - b.sequence);
  return (
    <div className="rounded-xl glass overflow-hidden">
      {sorted.map((step) => (
        <StepRow key={step.id} step={step} />
      ))}
    </div>
  );
}
