"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Plus, Workflow, Search, Loader2, Tag, Upload } from "lucide-react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/input";
import { StatusBadge } from "@/components/ui/status-badge";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Pagination } from "@/components/ui/pagination";
import { formatRelativeTime } from "@/lib/utils";

export default function WorkflowsPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");

  const workflows = useQuery({
    queryKey: ["workflows", search, page],
    queryFn: () => api.workflows.list({ search: search || undefined, page }),
  });

  function handleSearchChange(value: string) {
    setSearch(value);
    setPage(1); // a new search invalidates whatever page we were on
  }

  const createMutation = useMutation({
    mutationFn: () => api.workflows.create({ name, description }),
    onSuccess: (wf) => {
      toast.success("Workflow created");
      queryClient.invalidateQueries({ queryKey: ["workflows"] });
      setCreating(false);
      setName("");
      setDescription("");
      window.location.href = `/workflows/${wf.id}`;
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Failed to create workflow"),
  });

  const importInputRef = useRef<HTMLInputElement>(null);
  const importMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) => api.workflows.import(payload),
    onSuccess: (wf) => {
      toast.success("Workflow imported");
      queryClient.invalidateQueries({ queryKey: ["workflows"] });
      window.location.href = `/workflows/${wf.id}`;
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Import failed — check the JSON file"),
  });

  async function handleImportFile(file: File) {
    try {
      const text = await file.text();
      importMutation.mutate(JSON.parse(text));
    } catch {
      toast.error("Invalid workflow JSON file");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Workflows</h1>
          <p className="text-sm text-muted-foreground">Design multi-agent automations with the visual builder.</p>
        </div>
        <div className="flex gap-2">
          <input
            ref={importInputRef}
            type="file"
            accept="application/json"
            className="hidden"
            onChange={(e) => e.target.files?.[0] && handleImportFile(e.target.files[0])}
          />
          <Button variant="outline" onClick={() => importInputRef.current?.click()} disabled={importMutation.isPending}>
            {importMutation.isPending ? <Loader2 className="animate-spin" /> : <Upload />}
            Import
          </Button>
          <Button onClick={() => setCreating(true)}>
            <Plus /> New Workflow
          </Button>
        </div>
      </div>

      <div className="relative max-w-sm">
        <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input placeholder="Search workflows..." value={search} onChange={(e) => handleSearchChange(e.target.value)} className="pl-9" />
      </div>

      {workflows.isLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-40" />
          ))}
        </div>
      ) : workflows.data?.items.length === 0 ? (
        <EmptyState
          icon={Workflow}
          title="No workflows yet"
          description="Create your first workflow to orchestrate triggers, agents, and tools."
          action={
            <Button onClick={() => setCreating(true)} size="sm">
              <Plus /> New Workflow
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {workflows.data?.items.map((wf, i) => (
            <motion.div key={wf.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.03 }}>
              <Link href={`/workflows/${wf.id}`}>
                <Card className="flex h-full flex-col p-5 transition-colors hover:border-primary/40">
                  <div className="flex items-start justify-between">
                    <div className="flex size-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
                      <Workflow className="size-4.5" />
                    </div>
                    <StatusBadge status={wf.status} />
                  </div>
                  <h3 className="mt-3 text-sm font-semibold">{wf.name}</h3>
                  <p className="mt-1 line-clamp-2 flex-1 text-xs text-muted-foreground">{wf.description || "No description"}</p>
                  {wf.tags.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {wf.tags.map((tag) => (
                        <span key={tag} className="flex items-center gap-1 rounded border border-border px-1.5 py-0.5 text-[10px] text-muted-foreground">
                          <Tag className="size-2.5" /> {tag}
                        </span>
                      ))}
                    </div>
                  )}
                  <div className="mt-4 flex items-center justify-between text-[11px] text-muted-foreground">
                    <span>v{wf.version} · {wf.trigger_type}</span>
                    <span>{formatRelativeTime(wf.updated_at)}</span>
                  </div>
                </Card>
              </Link>
            </motion.div>
          ))}
        </div>
      )}

      {workflows.data && (
        <Pagination page={page} pageSize={workflows.data.page_size} total={workflows.data.total} onPageChange={setPage} />
      )}

      <Dialog open={creating} onOpenChange={setCreating}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>New Workflow</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="wf-name">Name</Label>
              <Input id="wf-name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Customer Complaint Triage" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="wf-desc">Description</Label>
              <Textarea id="wf-desc" value={description} onChange={(e) => setDescription(e.target.value)} rows={3} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setCreating(false)}>
              Cancel
            </Button>
            <Button onClick={() => createMutation.mutate()} disabled={!name || createMutation.isPending}>
              {createMutation.isPending && <Loader2 className="animate-spin" />}
              Create
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
