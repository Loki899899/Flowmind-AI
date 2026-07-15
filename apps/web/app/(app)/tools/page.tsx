"use client";

import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Wrench, Play, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";
import type { ToolDefinition } from "@/lib/types";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { JsonViewer } from "@/components/ui/json-viewer";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

function defaultArgsFor(tool: ToolDefinition): string {
  const props = (tool.parameters_schema.properties ?? {}) as Record<string, { type?: string }>;
  const example: Record<string, unknown> = {};
  for (const [key, schema] of Object.entries(props)) {
    if (schema.type === "string") example[key] = "example";
    else if (schema.type === "integer" || schema.type === "number") example[key] = 1;
    else if (schema.type === "array") example[key] = [];
    else if (schema.type === "object") example[key] = {};
    else if (schema.type === "boolean") example[key] = true;
  }
  return JSON.stringify(example, null, 2);
}

export default function ToolsPage() {
  const tools = useQuery({ queryKey: ["tools"], queryFn: api.tools.list });
  const [active, setActive] = useState<ToolDefinition | null>(null);
  const [argsText, setArgsText] = useState("{}");
  const [result, setResult] = useState<{ result: Record<string, unknown>; latency_ms: number } | null>(null);

  const invokeMutation = useMutation({
    mutationFn: () => api.tools.invoke(active!.key, JSON.parse(argsText)),
    onSuccess: (res) => setResult(res),
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Invocation failed — check your JSON arguments"),
  });

  function openTool(tool: ToolDefinition) {
    setActive(tool);
    setArgsText(defaultArgsFor(tool));
    setResult(null);
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Tools</h1>
        <p className="text-sm text-muted-foreground">The realistic tool registry available to every agent, with JSON-schema signatures.</p>
      </div>

      {tools.isLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-36" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {tools.data?.map((tool) => (
            <Card key={tool.key} className="flex flex-col p-5">
              <div className="flex items-start justify-between">
                <div className="flex size-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <Wrench className="size-4.5" />
                </div>
                <Badge variant="secondary">{tool.category}</Badge>
              </div>
              <h3 className="mt-3 text-sm font-semibold">{tool.name}</h3>
              <p className="mt-1 flex-1 text-xs text-muted-foreground">{tool.description}</p>
              <p className="mt-2 font-mono text-[10px] text-muted-foreground">{tool.key}</p>
              <Button size="sm" variant="outline" className="mt-4" onClick={() => openTool(tool)}>
                <Play className="size-3.5" /> Test Invoke
              </Button>
            </Card>
          ))}
        </div>
      )}

      <Dialog open={!!active} onOpenChange={(v) => !v && setActive(null)}>
        <DialogContent className="max-w-2xl max-h-[85vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>{active?.name}</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <div>
              <p className="mb-1.5 text-xs font-semibold">Parameters Schema</p>
              <JsonViewer data={active?.parameters_schema} />
            </div>
            <div>
              <p className="mb-1.5 text-xs font-semibold">Arguments</p>
              <Textarea rows={6} value={argsText} onChange={(e) => setArgsText(e.target.value)} className="text-[11px]" />
            </div>
            {result && (
              <div>
                <p className="mb-1.5 text-xs font-semibold">Result ({result.latency_ms}ms)</p>
                <JsonViewer data={result.result} />
              </div>
            )}
          </div>
          <DialogFooter>
            <Button
              onClick={() => {
                try {
                  JSON.parse(argsText);
                  invokeMutation.mutate();
                } catch {
                  toast.error("Arguments must be valid JSON");
                }
              }}
              disabled={invokeMutation.isPending}
            >
              {invokeMutation.isPending ? <Loader2 className="animate-spin" /> : <Play />}
              Invoke
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
