"use client";

import { useState } from "react";
import { X, Trash2 } from "lucide-react";
import type { Node } from "reactflow";
import { NODE_META } from "@/components/workflow/node-meta";
import type { FlowNodeData } from "@/components/workflow/flow-node";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/input";

export function NodeConfigPanel({
  node,
  onChange,
  onDelete,
  onClose,
}: {
  node: Node<FlowNodeData>;
  onChange: (nodeId: string, patch: Partial<FlowNodeData>) => void;
  onDelete: (nodeId: string) => void;
  onClose: () => void;
}) {
  // Callers must render this with `key={node.id}` so switching the selected
  // node remounts the panel — these lazy initializers then seed fresh state
  // per node without needing an effect to resync on node.id changes.
  const meta = NODE_META[node.data.type];
  const [label, setLabel] = useState(node.data.label);
  const [configText, setConfigText] = useState(() => JSON.stringify(node.data.config, null, 2));
  const [configError, setConfigError] = useState<string | null>(null);

  function commitLabel() {
    onChange(node.id, { label });
  }

  function commitConfig() {
    try {
      const parsed = JSON.parse(configText);
      setConfigError(null);
      onChange(node.id, { config: parsed });
    } catch {
      setConfigError("Invalid JSON");
    }
  }

  const Icon = meta.icon;

  return (
    <div className="flex w-80 shrink-0 flex-col border-l border-border bg-black/20">
      <div className="flex items-center justify-between border-b border-border p-4">
        <div className="flex items-center gap-2">
          <div className="flex size-7 items-center justify-center rounded-lg" style={{ background: `${meta.color}22`, color: meta.color }}>
            <Icon className="size-3.5" />
          </div>
          <p className="text-sm font-semibold">{meta.label} node</p>
        </div>
        <button onClick={onClose} className="opacity-60 hover:opacity-100">
          <X className="size-4" />
        </button>
      </div>
      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        <p className="text-xs text-muted-foreground">{meta.description}</p>
        <div className="space-y-1.5">
          <Label htmlFor="node-label">Label</Label>
          <Input id="node-label" value={label} onChange={(e) => setLabel(e.target.value)} onBlur={commitLabel} />
        </div>
        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <Label htmlFor="node-config">Config (JSON)</Label>
            {configError && <span className="text-[10px] text-destructive">{configError}</span>}
          </div>
          <Textarea
            id="node-config"
            value={configText}
            onChange={(e) => setConfigText(e.target.value)}
            onBlur={commitConfig}
            rows={12}
            className="text-[11px]"
          />
          <p className="text-[10px] text-muted-foreground">
            Reference upstream node output with <code className="text-accent-foreground">{"{{node_key.field}}"}</code>.
          </p>
        </div>
      </div>
      <div className="border-t border-border p-4">
        <Button variant="ghost" size="sm" className="w-full text-destructive hover:text-destructive" onClick={() => onDelete(node.id)}>
          <Trash2 className="size-3.5" /> Delete node
        </Button>
      </div>
    </div>
  );
}
