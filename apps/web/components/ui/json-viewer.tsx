"use client";

import { useState } from "react";
import { ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";

function ValueNode({ name, value, depth }: { name: string | null; value: unknown; depth: number }) {
  const [open, setOpen] = useState(depth < 1);
  const isObject = value !== null && typeof value === "object";
  const isArray = Array.isArray(value);

  if (!isObject) {
    return (
      <div className="flex gap-2 py-0.5 pl-2 font-mono text-xs" style={{ paddingLeft: depth * 14 }}>
        {name !== null && <span className="text-accent-foreground/80">{name}:</span>}
        <span
          className={cn(
            typeof value === "string" && "text-emerald-400",
            typeof value === "number" && "text-sky-400",
            typeof value === "boolean" && "text-amber-400",
            value === null && "text-muted-foreground"
          )}
        >
          {typeof value === "string" ? `"${value}"` : String(value)}
        </span>
      </div>
    );
  }

  const entries = isArray ? (value as unknown[]).map((v, i) => [String(i), v] as const) : Object.entries(value as Record<string, unknown>);

  return (
    <div>
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-1 py-0.5 font-mono text-xs hover:text-primary"
        style={{ paddingLeft: depth * 14 }}
      >
        <ChevronRight className={cn("size-3 shrink-0 transition-transform", open && "rotate-90")} />
        {name !== null && <span className="text-accent-foreground/80">{name}:</span>}
        <span className="text-muted-foreground">
          {isArray ? `Array(${entries.length})` : `Object(${entries.length})`}
        </span>
      </button>
      {open && (
        <div>
          {entries.length === 0 && (
            <div className="pl-2 text-xs text-muted-foreground" style={{ paddingLeft: (depth + 1) * 14 }}>
              (empty)
            </div>
          )}
          {entries.map(([k, v]) => (
            <ValueNode key={k} name={k} value={v} depth={depth + 1} />
          ))}
        </div>
      )}
    </div>
  );
}

export function JsonViewer({ data, className }: { data: unknown; className?: string }) {
  if (data === null || data === undefined) {
    return <p className={cn("text-xs text-muted-foreground italic", className)}>null</p>;
  }
  return (
    <div className={cn("overflow-x-auto rounded-lg bg-black/30 p-3", className)}>
      <ValueNode name={null} value={data} depth={0} />
    </div>
  );
}
