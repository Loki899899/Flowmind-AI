"use client";

import { NODE_TYPE_LIST } from "@/components/workflow/node-meta";
import type { NodeType } from "@/lib/types";

export function NodePalette({ onAdd }: { onAdd: (type: NodeType) => void }) {
  return (
    <div className="flex w-56 shrink-0 flex-col gap-1.5 overflow-y-auto border-r border-border p-3">
      <p className="px-1 pb-1 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground/70">Nodes</p>
      {NODE_TYPE_LIST.map((meta) => {
        const Icon = meta.icon;
        return (
          <button
            key={meta.type}
            onClick={() => onAdd(meta.type)}
            className="flex items-start gap-2.5 rounded-lg border border-border bg-white/[0.02] p-2.5 text-left transition-colors hover:border-primary/40 hover:bg-primary/5"
          >
            <div
              className="flex size-7 shrink-0 items-center justify-center rounded-lg"
              style={{ background: `${meta.color}22`, color: meta.color }}
            >
              <Icon className="size-3.5" />
            </div>
            <div className="min-w-0">
              <p className="text-xs font-medium">{meta.label}</p>
              <p className="truncate text-[10px] text-muted-foreground">{meta.description}</p>
            </div>
          </button>
        );
      })}
    </div>
  );
}
