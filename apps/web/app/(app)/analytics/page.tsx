"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { BarMetricChart } from "@/components/charts/bar-metric-chart";
import { LineMetricChart } from "@/components/charts/line-metric-chart";
import { PieMetricChart } from "@/components/charts/pie-metric-chart";

export default function AnalyticsPage() {
  const overview = useQuery({ queryKey: ["analytics-overview", 30], queryFn: () => api.analytics.overview(30) });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Analytics</h1>
        <p className="text-sm text-muted-foreground">Workflow, model, and tool usage across the last 30 days.</p>
      </div>

      {overview.isLoading ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-72" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Workflow Executions</CardTitle>
            </CardHeader>
            <CardContent>
              <BarMetricChart data={overview.data?.executions_over_time ?? []} color="#e4007a" />
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Success Rate</CardTitle>
            </CardHeader>
            <CardContent>
              <LineMetricChart data={overview.data?.success_rate_by_day ?? []} color="#22c55e" />
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Average Latency (ms)</CardTitle>
            </CardHeader>
            <CardContent>
              <LineMetricChart data={overview.data?.latency_by_day ?? []} color="#38bdf8" />
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Model Usage</CardTitle>
            </CardHeader>
            <CardContent>
              <PieMetricChart data={overview.data?.model_usage ?? []} />
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Top Tools Called</CardTitle>
            </CardHeader>
            <CardContent>
              <BarMetricChart data={overview.data?.tool_usage ?? []} color="#a855f7" />
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Top Integrations</CardTitle>
            </CardHeader>
            <CardContent>
              <PieMetricChart data={overview.data?.top_integrations ?? []} />
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
