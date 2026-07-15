"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { PlayCircle } from "lucide-react";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/status-badge";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { Pagination } from "@/components/ui/pagination";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { formatMs, formatRelativeTime, formatUsd } from "@/lib/utils";

const STATUSES = ["queued", "running", "succeeded", "failed", "cancelled", "waiting_approval"];

export default function ExecutionsPage() {
  const router = useRouter();
  const [status, setStatus] = useState<string | undefined>(undefined);
  const [page, setPage] = useState(1);

  const executions = useQuery({
    queryKey: ["executions", status, page],
    queryFn: () => api.executions.list({ status, page }),
    refetchInterval: 5000,
  });

  function handleStatusChange(value: string) {
    setStatus(value === "all" ? undefined : value);
    setPage(1);
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Executions</h1>
          <p className="text-sm text-muted-foreground">Every workflow run — status, cost, latency, and full step trace.</p>
        </div>
        <Select value={status ?? "all"} onValueChange={handleStatusChange}>
          <SelectTrigger className="w-40">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All statuses</SelectItem>
            {STATUSES.map((s) => (
              <SelectItem key={s} value={s}>
                {s}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {executions.isLoading ? (
        <Skeleton className="h-96" />
      ) : executions.data?.items.length === 0 ? (
        <EmptyState icon={PlayCircle} title="No executions" description="Run a workflow to see it appear here in real time." />
      ) : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs text-muted-foreground">
                  <th className="p-4 font-medium">Status</th>
                  <th className="p-4 font-medium">Triggered by</th>
                  <th className="p-4 font-medium">Tokens</th>
                  <th className="p-4 font-medium">Cost</th>
                  <th className="p-4 font-medium">Latency</th>
                  <th className="p-4 font-medium">Started</th>
                </tr>
              </thead>
              <tbody>
                {executions.data?.items.map((exec) => (
                  <tr
                    key={exec.id}
                    className="cursor-pointer border-b border-border/60 last:border-0 hover:bg-white/[0.02]"
                    onClick={() => router.push(`/executions/${exec.id}`)}
                  >
                    <td className="p-4"><StatusBadge status={exec.status} /></td>
                    <td className="p-4 text-xs text-muted-foreground">{exec.triggered_by}</td>
                    <td className="p-4 text-xs">{exec.tokens_used.toLocaleString()}</td>
                    <td className="p-4 text-xs">{formatUsd(exec.cost_usd)}</td>
                    <td className="p-4 text-xs">{formatMs(exec.latency_ms)}</td>
                    <td className="p-4 text-xs text-muted-foreground">{formatRelativeTime(exec.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} pageSize={executions.data!.page_size} total={executions.data!.total} onPageChange={setPage} />
        </Card>
      )}
    </div>
  );
}
