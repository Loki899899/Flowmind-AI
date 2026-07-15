"use client";

import { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, GitCompare, History, Loader2, RotateCcw, Save } from "lucide-react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Textarea } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { DiffViewer } from "@/components/ui/diff-viewer";
import { formatDate } from "@/lib/utils";

export default function PromptDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const promptId = params.id;

  const { data: prompt, isLoading } = useQuery({ queryKey: ["prompt", promptId], queryFn: () => api.prompts.get(promptId) });
  const [draft, setDraft] = useState<string | null>(null);
  const [changeNote, setChangeNote] = useState("");
  const [diffFrom, setDiffFrom] = useState<string | null>(null);
  const [diffTo, setDiffTo] = useState<string | null>(null);

  const currentVersion = prompt?.versions.find((v) => v.id === prompt.current_version_id) ?? prompt?.versions.at(-1);
  const content = draft ?? currentVersion?.content ?? "";

  const addVersionMutation = useMutation({
    mutationFn: () => api.prompts.addVersion(promptId, { content, change_note: changeNote || undefined }),
    onSuccess: () => {
      toast.success("New version published");
      queryClient.invalidateQueries({ queryKey: ["prompt", promptId] });
      setDraft(null);
      setChangeNote("");
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Failed to save version"),
  });

  const rollbackMutation = useMutation({
    mutationFn: (versionId: string) => api.prompts.rollback(promptId, versionId),
    onSuccess: () => {
      toast.success("Rolled back");
      queryClient.invalidateQueries({ queryKey: ["prompt", promptId] });
    },
  });

  const diffQuery = useQuery({
    queryKey: ["prompt-diff", promptId, diffFrom, diffTo],
    queryFn: () => api.prompts.diff(promptId, Number(diffFrom), Number(diffTo)),
    enabled: !!diffFrom && !!diffTo && diffFrom !== diffTo,
  });

  if (isLoading || !prompt) {
    return (
      <div className="flex h-full items-center justify-center">
        <Loader2 className="size-6 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <Button variant="ghost" size="icon" onClick={() => router.push("/prompts")}>
          <ArrowLeft className="size-4" />
        </Button>
        <div>
          <div className="flex items-center gap-2">
            <p className="text-sm font-semibold">{prompt.name}</p>
            {prompt.agent_role && <Badge variant="secondary">{prompt.agent_role}</Badge>}
          </div>
          <p className="text-xs text-muted-foreground">{prompt.description}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="p-5 lg:col-span-2">
          <div className="mb-3 flex items-center justify-between">
            <p className="text-sm font-semibold">Editor</p>
            <span className="text-[11px] text-muted-foreground">
              v{currentVersion?.version_number} current
            </span>
          </div>
          <Textarea rows={16} value={content} onChange={(e) => setDraft(e.target.value)} className="text-xs" />
          <div className="mt-3 space-y-1.5">
            <Label htmlFor="change-note">Change note</Label>
            <Textarea id="change-note" rows={2} value={changeNote} onChange={(e) => setChangeNote(e.target.value)} placeholder="Tightened tone, added tool-selection guidance" />
          </div>
          <Button className="mt-3" onClick={() => addVersionMutation.mutate()} disabled={!draft || addVersionMutation.isPending}>
            {addVersionMutation.isPending ? <Loader2 className="animate-spin" /> : <Save />}
            Publish new version
          </Button>
        </Card>

        <Card className="p-5">
          <div className="mb-3 flex items-center gap-2">
            <History className="size-4 text-primary" />
            <p className="text-sm font-semibold">Version History</p>
          </div>
          <div className="space-y-2">
            {[...prompt.versions].reverse().map((v) => (
              <div key={v.id} className="rounded-lg border border-border bg-white/[0.02] p-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium">
                    v{v.version_number} {v.id === prompt.current_version_id && <Badge variant="success" className="ml-1">current</Badge>}
                  </span>
                  <span className="text-[10px] text-muted-foreground">{formatDate(v.created_at)}</span>
                </div>
                {v.change_note && <p className="mt-1 text-[11px] text-muted-foreground">{v.change_note}</p>}
                {v.id !== prompt.current_version_id && (
                  <Button
                    size="sm"
                    variant="ghost"
                    className="mt-2 h-7 px-2 text-[11px]"
                    onClick={() => rollbackMutation.mutate(v.id)}
                  >
                    <RotateCcw className="size-3" /> Rollback
                  </Button>
                )}
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Card className="p-5">
        <div className="mb-3 flex items-center gap-2">
          <GitCompare className="size-4 text-primary" />
          <p className="text-sm font-semibold">Compare versions</p>
        </div>
        <div className="flex items-center gap-3">
          <Select value={diffFrom ?? undefined} onValueChange={setDiffFrom}>
            <SelectTrigger className="w-32">
              <SelectValue placeholder="From" />
            </SelectTrigger>
            <SelectContent>
              {prompt.versions.map((v) => (
                <SelectItem key={v.id} value={String(v.version_number)}>
                  v{v.version_number}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <span className="text-xs text-muted-foreground">→</span>
          <Select value={diffTo ?? undefined} onValueChange={setDiffTo}>
            <SelectTrigger className="w-32">
              <SelectValue placeholder="To" />
            </SelectTrigger>
            <SelectContent>
              {prompt.versions.map((v) => (
                <SelectItem key={v.id} value={String(v.version_number)}>
                  v{v.version_number}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        {diffQuery.data && (
          <div className="mt-4">
            <DiffViewer diff={diffQuery.data.diff || "No differences."} />
          </div>
        )}
      </Card>
    </div>
  );
}
