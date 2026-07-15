import { Badge } from "@/components/ui/badge";
import { titleCase } from "@/lib/utils";

const STATUS_VARIANT: Record<string, "default" | "secondary" | "outline" | "success" | "warning" | "destructive"> = {
  succeeded: "success",
  connected: "success",
  active: "success",
  approved: "success",
  running: "warning",
  queued: "outline",
  pending: "outline",
  connecting: "warning",
  retrying: "warning",
  waiting_approval: "warning",
  draft: "outline",
  paused: "outline",
  disconnected: "outline",
  skipped: "secondary",
  failed: "destructive",
  error: "destructive",
  cancelled: "destructive",
  archived: "secondary",
};

export function StatusBadge({ status }: { status: string }) {
  return <Badge variant={STATUS_VARIANT[status] ?? "secondary"}>{titleCase(status)}</Badge>;
}
