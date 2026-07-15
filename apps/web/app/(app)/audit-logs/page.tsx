"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ShieldCheck } from "lucide-react";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { Pagination } from "@/components/ui/pagination";
import { formatDate } from "@/lib/utils";

export default function AuditLogsPage() {
  const [page, setPage] = useState(1);
  const logs = useQuery({ queryKey: ["audit-logs", page], queryFn: () => api.auditLogs.list(page) });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Audit Log</h1>
        <p className="text-sm text-muted-foreground">Destructive and configuration-changing actions, with actor and timestamp.</p>
      </div>

      {logs.isLoading ? (
        <Skeleton className="h-96" />
      ) : logs.data?.items.length === 0 ? (
        <EmptyState icon={ShieldCheck} title="No audit events" description="Deleting a workflow, disconnecting an integration, or rolling back a prompt will appear here." />
      ) : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs text-muted-foreground">
                  <th className="p-4 font-medium">Action</th>
                  <th className="p-4 font-medium">Resource</th>
                  <th className="p-4 font-medium">When</th>
                </tr>
              </thead>
              <tbody>
                {logs.data?.items.map((log) => (
                  <tr key={log.id} className="border-b border-border/60 last:border-0">
                    <td className="p-4 font-mono text-xs">{log.action}</td>
                    <td className="p-4 text-xs text-muted-foreground">{log.resource_type}</td>
                    <td className="p-4 text-xs text-muted-foreground">{formatDate(log.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} pageSize={logs.data!.page_size} total={logs.data!.total} onPageChange={setPage} />
        </Card>
      )}
    </div>
  );
}
