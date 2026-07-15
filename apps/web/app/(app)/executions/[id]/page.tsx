"use client";

import { useEffect } from "react";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, RotateCcw, Ban, CheckCheck, Coins, Gauge, DollarSign, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api, ApiError, streamSSE } from "@/lib/api";
import type { ExecutionDetail, ExecutionStep } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/status-badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { JsonViewer } from "@/components/ui/json-viewer";
import { ExecutionTimeline } from "@/components/execution/timeline";
import { AiTrace } from "@/components/execution/ai-trace";
import { formatMs, formatUsd } from "@/lib/utils";

const TERMINAL = new Set(["succeeded", "failed", "cancelled"]);

export default function ExecutionDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const executionId = params.id;

  const { data: execution, isLoading } = useQuery({
    queryKey: ["execution", executionId],
    queryFn: () => api.executions.get(executionId),
  });

  // Live updates flow straight into the query cache (not local state) so
  // there's a single source of truth — the SSE loop is a subscription to an
  // external system, which is exactly what an effect is for.
  useEffect(() => {
    if (!execution || TERMINAL.has(execution.status)) return;
    const controller = new AbortController();
    const queryKey = ["execution", executionId] as const;

    (async () => {
      try {
        for await (const evt of streamSSE(api.executions.streamUrl(executionId), controller.signal)) {
          if (evt.event === "step") {
            const step: ExecutionStep = JSON.parse(evt.data);
            queryClient.setQueryData<ExecutionDetail>(queryKey, (prev) => {
              if (!prev) return prev;
              const idx = prev.steps.findIndex((s) => s.id === step.id);
              const steps = idx >= 0 ? prev.steps.map((s, i) => (i === idx ? step : s)) : [...prev.steps, step];
              return { ...prev, steps };
            });
          } else if (evt.event === "status") {
            const { status } = JSON.parse(evt.data);
            queryClient.setQueryData<ExecutionDetail>(queryKey, (prev) => (prev ? { ...prev, status } : prev));
            if (TERMINAL.has(status) || status === "waiting_approval") {
              queryClient.invalidateQueries({ queryKey });
            }
          }
        }
      } catch {
        /* stream closed */
      }
    })();

    return () => controller.abort();
    // `execution` is intentionally omitted: the effect only needs to restart
    // the SSE connection when the execution starts existing or its status
    // changes (e.g. queued -> running), not on every step it streams in —
    // depending on the whole object would tear down and reopen the
    // connection on each incoming step.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [execution?.status, executionId, queryClient]);

  const approveMutation = useMutation({
    mutationFn: (nodeKey: string) => api.executions.approve(executionId, nodeKey),
    onSuccess: () => {
      toast.success("Approved — resuming workflow");
      queryClient.invalidateQueries({ queryKey: ["execution", executionId] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Approve failed"),
  });

  const retryMutation = useMutation({
    mutationFn: () => api.executions.retry(executionId),
    onSuccess: () => {
      toast.success("Retrying from the failed step");
      queryClient.invalidateQueries({ queryKey: ["execution", executionId] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Retry failed"),
  });

  const cancelMutation = useMutation({
    mutationFn: () => api.executions.cancel(executionId),
    onSuccess: () => {
      toast.success("Execution cancelled");
      queryClient.invalidateQueries({ queryKey: ["execution", executionId] });
    },
  });

  if (isLoading || !execution) {
    return (
      <div className="flex h-full items-center justify-center">
        <Loader2 className="size-6 animate-spin text-primary" />
      </div>
    );
  }

  const { steps, status } = execution;
  const pendingApproval = steps.find((s) => s.status === "pending" && s.step_type === "node");

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="icon" onClick={() => router.push("/executions")}>
            <ArrowLeft className="size-4" />
          </Button>
          <div>
            <div className="flex items-center gap-2">
              <p className="text-sm font-semibold">Execution</p>
              <StatusBadge status={status} />
            </div>
            <p className="font-mono text-[11px] text-muted-foreground">{execution.id}</p>
          </div>
        </div>
        <div className="flex gap-2">
          {status === "waiting_approval" && pendingApproval && (
            <Button size="sm" onClick={() => approveMutation.mutate(pendingApproval.node_key!)} disabled={approveMutation.isPending}>
              {approveMutation.isPending ? <Loader2 className="animate-spin" /> : <CheckCheck />}
              Approve &quot;{pendingApproval.name}&quot;
            </Button>
          )}
          {status === "failed" && (
            <Button size="sm" variant="outline" onClick={() => retryMutation.mutate()} disabled={retryMutation.isPending}>
              {retryMutation.isPending ? <Loader2 className="animate-spin" /> : <RotateCcw />}
              Retry failed step
            </Button>
          )}
          {!TERMINAL.has(status) && status !== "waiting_approval" && (
            <Button size="sm" variant="ghost" className="text-destructive" onClick={() => cancelMutation.mutate()}>
              <Ban /> Cancel
            </Button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Card className="flex items-center gap-3 p-4">
          <Coins className="size-4 text-primary" />
          <div>
            <p className="text-[11px] text-muted-foreground">Tokens</p>
            <p className="text-sm font-semibold">{execution.tokens_used.toLocaleString()}</p>
          </div>
        </Card>
        <Card className="flex items-center gap-3 p-4">
          <DollarSign className="size-4 text-primary" />
          <div>
            <p className="text-[11px] text-muted-foreground">Est. Cost</p>
            <p className="text-sm font-semibold">{formatUsd(execution.cost_usd)}</p>
          </div>
        </Card>
        <Card className="flex items-center gap-3 p-4">
          <Gauge className="size-4 text-primary" />
          <div>
            <p className="text-[11px] text-muted-foreground">Latency</p>
            <p className="text-sm font-semibold">{formatMs(execution.latency_ms)}</p>
          </div>
        </Card>
        <Card className="flex items-center gap-3 p-4">
          <div>
            <p className="text-[11px] text-muted-foreground">Steps</p>
            <p className="text-sm font-semibold">{steps.length}</p>
          </div>
        </Card>
      </div>

      {execution.error && (
        <Card className="border-destructive/30 bg-destructive/5 p-4">
          <p className="text-xs font-medium text-destructive">Error</p>
          <p className="mt-1 font-mono text-xs text-destructive/80">{execution.error}</p>
        </Card>
      )}

      <Tabs defaultValue="trace">
        <TabsList>
          <TabsTrigger value="trace">AI Trace</TabsTrigger>
          <TabsTrigger value="timeline">Timeline</TabsTrigger>
          <TabsTrigger value="io">Input / Output</TabsTrigger>
        </TabsList>
        <TabsContent value="trace">
          <AiTrace steps={steps} />
        </TabsContent>
        <TabsContent value="timeline">
          <ExecutionTimeline steps={steps} />
        </TabsContent>
        <TabsContent value="io">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <Card className="p-4">
              <p className="mb-2 text-xs font-semibold">Input Payload</p>
              <JsonViewer data={execution.input_payload} />
            </Card>
            <Card className="p-4">
              <p className="mb-2 text-xs font-semibold">Output Payload</p>
              <JsonViewer data={execution.output_payload} />
            </Card>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}
