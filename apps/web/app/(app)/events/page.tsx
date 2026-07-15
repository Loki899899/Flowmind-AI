"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Radio } from "lucide-react";
import { api } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { JsonViewer } from "@/components/ui/json-viewer";
import { Pagination } from "@/components/ui/pagination";
import { formatDate } from "@/lib/utils";

export default function EventsPage() {
  const [page, setPage] = useState(1);
  const events = useQuery({ queryKey: ["events", page], queryFn: () => api.events.list({ page }), refetchInterval: 8000 });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Event Log</h1>
        <p className="text-sm text-muted-foreground">
          Append-only stream backing the event-driven architecture — workflow.executed, ticket.created, integration.connected, and more.
        </p>
      </div>

      {events.isLoading ? (
        <Skeleton className="h-96" />
      ) : events.data?.items.length === 0 ? (
        <EmptyState icon={Radio} title="No events yet" description="Events are recorded automatically as workflows run and integrations change." />
      ) : (
        <div className="space-y-2">
          {events.data?.items.map((event) => (
            <Card key={event.id} className="p-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Badge>{event.type}</Badge>
                  <span className="text-xs text-muted-foreground">via {event.source}</span>
                </div>
                <span className="text-[11px] text-muted-foreground">{formatDate(event.created_at)}</span>
              </div>
              {Object.keys(event.payload).length > 0 && (
                <div className="mt-2">
                  <JsonViewer data={event.payload} />
                </div>
              )}
            </Card>
          ))}
        </div>
      )}

      {events.data && (
        <Pagination page={page} pageSize={events.data.page_size} total={events.data.total} onPageChange={setPage} />
      )}
    </div>
  );
}
