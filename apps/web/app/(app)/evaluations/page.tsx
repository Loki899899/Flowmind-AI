"use client";

import { useQuery } from "@tanstack/react-query";
import { Gauge, Target, ShieldCheck, Wrench, BrainCircuit, DollarSign } from "lucide-react";
import { api } from "@/lib/api";
import { StatCard } from "@/components/ui/stat-card";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { Pagination } from "@/components/ui/pagination";
import { formatDate, formatMs, formatUsd } from "@/lib/utils";
import { useState } from "react";

function ScoreBar({ value }: { value: number }) {
  const color = value >= 0.8 ? "bg-success" : value >= 0.6 ? "bg-warning" : "bg-destructive";
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-white/10">
        <div className={`h-full ${color}`} style={{ width: `${value * 100}%` }} />
      </div>
      <span className="text-[11px] tabular-nums text-muted-foreground">{(value * 100).toFixed(0)}%</span>
    </div>
  );
}

export default function EvaluationsPage() {
  const [page, setPage] = useState(1);
  const summary = useQuery({ queryKey: ["evaluations-summary"], queryFn: api.evaluations.summary });
  const evaluations = useQuery({ queryKey: ["evaluations", page], queryFn: () => api.evaluations.list(page) });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">AI Evaluations</h1>
        <p className="text-sm text-muted-foreground">LLM-as-judge scoring for every Reviewer Agent response.</p>
      </div>

      {summary.isLoading ? (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-24" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
          <StatCard label="Groundedness" value={`${((summary.data?.avg_groundedness ?? 0) * 100).toFixed(0)}%`} icon={Target} />
          <StatCard label="Relevance" value={`${((summary.data?.avg_relevance ?? 0) * 100).toFixed(0)}%`} icon={Gauge} />
          <StatCard label="Faithfulness" value={`${((summary.data?.avg_faithfulness ?? 0) * 100).toFixed(0)}%`} icon={ShieldCheck} />
          <StatCard label="Tool Accuracy" value={`${((summary.data?.avg_tool_accuracy ?? 0) * 100).toFixed(0)}%`} icon={Wrench} />
          <StatCard label="Confidence" value={`${((summary.data?.avg_confidence ?? 0) * 100).toFixed(0)}%`} icon={BrainCircuit} />
          <StatCard label="Total Cost" value={formatUsd(summary.data?.total_cost_usd)} icon={DollarSign} />
        </div>
      )}

      {evaluations.isLoading ? (
        <Skeleton className="h-96" />
      ) : evaluations.data?.items.length === 0 ? (
        <EmptyState icon={Gauge} title="No evaluations yet" description="Run a workflow with an LLM node to generate reviewer scores." />
      ) : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs text-muted-foreground">
                  <th className="p-4 font-medium">Model</th>
                  <th className="p-4 font-medium">Groundedness</th>
                  <th className="p-4 font-medium">Relevance</th>
                  <th className="p-4 font-medium">Faithfulness</th>
                  <th className="p-4 font-medium">Tool Accuracy</th>
                  <th className="p-4 font-medium">Confidence</th>
                  <th className="p-4 font-medium">Latency</th>
                  <th className="p-4 font-medium">Cost</th>
                  <th className="p-4 font-medium">When</th>
                </tr>
              </thead>
              <tbody>
                {evaluations.data?.items.map((ev) => (
                  <tr key={ev.id} className="border-b border-border/60 last:border-0">
                    <td className="p-4 font-mono text-[11px]">{ev.model}</td>
                    <td className="p-4"><ScoreBar value={ev.groundedness} /></td>
                    <td className="p-4"><ScoreBar value={ev.relevance} /></td>
                    <td className="p-4"><ScoreBar value={ev.faithfulness} /></td>
                    <td className="p-4"><ScoreBar value={ev.tool_accuracy} /></td>
                    <td className="p-4"><ScoreBar value={ev.confidence} /></td>
                    <td className="p-4 text-xs">{formatMs(ev.latency_ms)}</td>
                    <td className="p-4 text-xs">{formatUsd(ev.estimated_cost_usd)}</td>
                    <td className="p-4 text-xs text-muted-foreground">{formatDate(ev.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} pageSize={evaluations.data!.page_size} total={evaluations.data!.total} onPageChange={setPage} />
        </Card>
      )}
    </div>
  );
}
