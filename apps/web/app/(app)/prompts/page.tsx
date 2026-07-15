"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, Plus, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { formatRelativeTime } from "@/lib/utils";

export default function PromptsPage() {
  const queryClient = useQueryClient();
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [agentRole, setAgentRole] = useState("");
  const [content, setContent] = useState("You are the ... Agent in FlowMind AI.\n\n");

  const prompts = useQuery({ queryKey: ["prompts"], queryFn: () => api.prompts.list() });

  const createMutation = useMutation({
    mutationFn: () => api.prompts.create({ name, agent_role: agentRole || undefined, content }),
    onSuccess: () => {
      toast.success("Prompt created");
      queryClient.invalidateQueries({ queryKey: ["prompts"] });
      setCreating(false);
      setName("");
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Failed to create prompt"),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Prompt Library</h1>
          <p className="text-sm text-muted-foreground">Versioned system prompts for every agent — with diff and rollback.</p>
        </div>
        <Button onClick={() => setCreating(true)}>
          <Plus /> New Prompt
        </Button>
      </div>

      {prompts.isLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-32" />
          ))}
        </div>
      ) : prompts.data?.length === 0 ? (
        <EmptyState icon={FileText} title="No prompts yet" description="Create system prompts to version and roll back agent behavior." />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {prompts.data?.map((prompt) => (
            <Link key={prompt.id} href={`/prompts/${prompt.id}`}>
              <Card className="flex h-full flex-col p-5 transition-colors hover:border-primary/40">
                <div className="flex items-start justify-between">
                  <div className="flex size-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <FileText className="size-4.5" />
                  </div>
                  {prompt.agent_role && <Badge variant="secondary">{prompt.agent_role}</Badge>}
                </div>
                <h3 className="mt-3 text-sm font-semibold">{prompt.name}</h3>
                <p className="mt-1 line-clamp-2 flex-1 text-xs text-muted-foreground">{prompt.description}</p>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {prompt.tags.map((tag) => (
                    <span key={tag} className="rounded border border-border px-1.5 py-0.5 text-[10px] text-muted-foreground">
                      {tag}
                    </span>
                  ))}
                </div>
                <p className="mt-4 text-[11px] text-muted-foreground">Updated {formatRelativeTime(prompt.updated_at)}</p>
              </Card>
            </Link>
          ))}
        </div>
      )}

      <Dialog open={creating} onOpenChange={setCreating}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>New Prompt</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="prompt-name">Name</Label>
              <Input id="prompt-name" value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="prompt-role">Agent role (optional)</Label>
              <Input id="prompt-role" value={agentRole} onChange={(e) => setAgentRole(e.target.value)} placeholder="planner" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="prompt-content">Content</Label>
              <Textarea id="prompt-content" rows={8} value={content} onChange={(e) => setContent(e.target.value)} />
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
