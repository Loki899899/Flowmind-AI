"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Workflow, Radio, Coins, Gauge, Plug, CheckCircle2, ArrowUpRight } from "lucide-react";
import { api } from "@/lib/api";
import { StatCard } from "@/components/ui/stat-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/status-badge";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { MiniAreaChart } from "@/components/charts/mini-area-chart";
import { formatMs, formatRelativeTime, formatUsd } from "@/lib/utils";

export default function DashboardPage() {
  const metrics = useQuery({ queryKey: ["dashboard-metrics"], queryFn: api.analytics.dashboard });
  const overview = useQuery({ queryKey: ["analytics-overview", 14], queryFn: () => api.analytics.overview(14) });
  const executions = useQuery({ queryKey: ["recent-executions"], queryFn: () => api.executions.list({ page: 1 }) });
  const integrations = useQuery({ queryKey: ["integrations"], queryFn: api.integrations.list });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Dashboard</h1>
          <p className="text-sm text-muted-foreground">Real-time overview of your workflows and AI agent activity.</p>
        </div>
      </div>

      {metrics.isLoading ? (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-28" />
          ))}
        </div>
      ) : (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className="grid grid-cols-2 gap-4 lg:grid-cols-5"
        >
          <StatCard label="Workflows" value={String(metrics.data?.workflow_count ?? 0)} icon={Workflow} />
          <StatCard label="Events Today" value={String(metrics.data?.events_today ?? 0)} icon={Radio} />
          <StatCard label="Tokens Today" value={(metrics.data?.tokens_consumed_today ?? 0).toLocaleString()} icon={Coins} />
          <StatCard label="Avg Latency" value={formatMs(metrics.data?.avg_latency_ms)} icon={Gauge} />
          <StatCard label="Active Integrations" value={String(metrics.data?.active_integrations ?? 0)} icon={Plug} />
        </motion.div>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="p-5 lg:col-span-2">
          <div className="mb-2 flex items-center justify-between">
            <div>
              <p className="text-sm font-semibold">Executions (14 days)</p>
              <p className="text-xs text-muted-foreground">Workflow runs across all triggers</p>
            </div>
            <div className="flex items-center gap-1.5 text-xs font-medium text-success">
              <CheckCircle2 className="size-3.5" />
              {metrics.data ? `${Math.round(metrics.data.success_rate * 100)}% success` : "—"}
            </div>
          </div>
          {overview.isLoading ? (
            <Skeleton className="h-20" />
          ) : (
            <MiniAreaChart data={overview.data?.executions_over_time ?? []} />
          )}
        </Card>

        <Card className="p-5">
          <p className="mb-3 text-sm font-semibold">Active Integrations</p>
          <div className="space-y-2">
            {integrations.isLoading && <Skeleton className="h-32" />}
            {integrations.data
              ?.filter((i) => i.status === "connected")
              .slice(0, 5)
              .map((integration) => (
                <div key={integration.id} className="flex items-center justify-between rounded-md bg-white/[0.02] px-3 py-2">
                  <span className="text-xs font-medium">{integration.name}</span>
                  <StatusBadge status={integration.status} />
                </div>
              ))}
            {integrations.data?.filter((i) => i.status === "connected").length === 0 && (
              <p className="text-xs text-muted-foreground">No integrations connected yet.</p>
            )}
          </div>
          <Link href="/integrations" className="mt-4 flex items-center gap-1 text-xs font-medium text-primary hover:underline">
            Manage integrations <ArrowUpRight className="size-3" />
          </Link>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex-row items-center justify-between space-y-0">
          <CardTitle>Recent Executions</CardTitle>
          <Link href="/executions" className="text-xs font-medium text-primary hover:underline">
            View all
          </Link>
        </CardHeader>
        <CardContent>
          {executions.isLoading && <Skeleton className="h-48" />}
          {executions.data?.items.length === 0 && (
            <EmptyState
              icon={Workflow}
              title="No executions yet"
              description="Run a workflow to see live agent traces, tool calls, and evaluations here."
            />
          )}
          {executions.data && executions.data.items.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-left text-xs text-muted-foreground">
                    <th className="pb-2 font-medium">Status</th>
                    <th className="pb-2 font-medium">Triggered by</th>
                    <th className="pb-2 font-medium">Tokens</th>
                    <th className="pb-2 font-medium">Cost</th>
                    <th className="pb-2 font-medium">Latency</th>
                    <th className="pb-2 font-medium">When</th>
                  </tr>
                </thead>
                <tbody>
                  {executions.data.items.slice(0, 8).map((exec) => (
                    <tr
                      key={exec.id}
                      className="cursor-pointer border-b border-border/60 last:border-0 hover:bg-white/[0.02]"
                      onClick={() => (window.location.href = `/executions/${exec.id}`)}
                    >
                      <td className="py-2.5"><StatusBadge status={exec.status} /></td>
                      <td className="py-2.5 text-xs text-muted-foreground">{exec.triggered_by}</td>
                      <td className="py-2.5 text-xs">{exec.tokens_used.toLocaleString()}</td>
                      <td className="py-2.5 text-xs">{formatUsd(exec.cost_usd)}</td>
                      <td className="py-2.5 text-xs">{formatMs(exec.latency_ms)}</td>
                      <td className="py-2.5 text-xs text-muted-foreground">{formatRelativeTime(exec.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
