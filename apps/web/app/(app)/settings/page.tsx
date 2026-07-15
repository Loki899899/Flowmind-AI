"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Save, Cpu, KeyRound, Brain, Plus, Trash2, Users } from "lucide-react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";
import type { WorkspaceSettings } from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from "@/components/ui/dialog";
import { useAuthStore } from "@/stores/auth-store";
import { formatRelativeTime } from "@/lib/utils";

const ROLES = ["owner", "admin", "member", "viewer"];

export default function SettingsPage() {
  const workspaces = useAuthStore((s) => s.workspaces);
  const activeWorkspaceId = useAuthStore((s) => s.activeWorkspaceId);
  const workspace = workspaces.find((w) => w.id === activeWorkspaceId);

  const settings = useQuery({ queryKey: ["settings"], queryFn: api.settings.get });

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Settings</h1>
        <p className="text-sm text-muted-foreground">Workspace configuration, LLM provider, and members.</p>
      </div>

      <Tabs defaultValue="general">
        <TabsList>
          <TabsTrigger value="general">General</TabsTrigger>
          <TabsTrigger value="members">Members</TabsTrigger>
        </TabsList>

        <TabsContent value="general" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Workspace</CardTitle>
              <CardDescription>Basic workspace details</CardDescription>
            </CardHeader>
            <CardContent className="grid grid-cols-2 gap-4">
              <div className="space-y-1.5">
                <Label>Name</Label>
                <Input value={workspace?.name ?? ""} disabled />
              </div>
              <div className="space-y-1.5">
                <Label>Plan</Label>
                <Input value={workspace?.plan ?? ""} disabled className="capitalize" />
              </div>
            </CardContent>
          </Card>

          {settings.isLoading || !settings.data ? <Skeleton className="h-72" /> : <SettingsForm initial={settings.data} />}
        </TabsContent>

        <TabsContent value="members">
          {workspace && <MembersPanel workspaceId={workspace.id} canManage={workspace.role === "owner" || workspace.role === "admin"} />}
        </TabsContent>
      </Tabs>
    </div>
  );
}

function SettingsForm({ initial }: { initial: WorkspaceSettings }) {
  const queryClient = useQueryClient();
  // Lazy initializer runs once, seeded from the already-loaded query data —
  // no effect needed to sync fetched data into local state.
  const [form, setForm] = useState(() => ({
    chat_model: initial.chat_model,
    embedding_model: initial.embedding_model,
    mock_llm: initial.mock_llm,
    max_retries: initial.max_retries,
    memory_window: initial.memory_window,
  }));

  const updateMutation = useMutation({
    mutationFn: () => api.settings.update(form),
    onSuccess: () => {
      toast.success("Settings saved");
      queryClient.invalidateQueries({ queryKey: ["settings"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Failed to save settings"),
  });

  return (
    <>
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Cpu className="size-4 text-primary" />
            <CardTitle>LLM Provider</CardTitle>
          </div>
          <CardDescription>Model used by every agent node. MOCK_LLM mode runs the full pipeline offline with zero API cost.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center justify-between rounded-lg border border-border bg-white/[0.02] p-3">
            <div>
              <p className="text-xs font-medium">Mock LLM mode</p>
              <p className="text-[11px] text-muted-foreground">Deterministic offline responses — no API key required</p>
            </div>
            <Switch checked={form.mock_llm} onCheckedChange={(v) => setForm((f) => ({ ...f, mock_llm: v }))} />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <Label>Chat model</Label>
              <Input value={form.chat_model} onChange={(e) => setForm((f) => ({ ...f, chat_model: e.target.value }))} />
            </div>
            <div className="space-y-1.5">
              <Label>Embedding model</Label>
              <Input value={form.embedding_model} onChange={(e) => setForm((f) => ({ ...f, embedding_model: e.target.value }))} />
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Brain className="size-4 text-primary" />
            <CardTitle>Agent Behavior</CardTitle>
          </div>
          <CardDescription>Reviewer retry policy and conversation memory window</CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <Label>Max reviewer retries</Label>
            <Input
              type="number"
              min={0}
              max={5}
              value={form.max_retries}
              onChange={(e) => setForm((f) => ({ ...f, max_retries: Number(e.target.value) }))}
            />
          </div>
          <div className="space-y-1.5">
            <Label>Memory window (messages)</Label>
            <Input
              type="number"
              min={1}
              max={200}
              value={form.memory_window}
              onChange={(e) => setForm((f) => ({ ...f, memory_window: Number(e.target.value) }))}
            />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <KeyRound className="size-4 text-primary" />
            <CardTitle>API Keys</CardTitle>
          </div>
          <CardDescription>Configured via environment variables on the API service, not editable here for security.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-2">
          <div className="flex items-center justify-between rounded-lg border border-border bg-white/[0.02] p-3 text-xs">
            <span className="text-muted-foreground">OPENAI_API_KEY</span>
            <span className="font-mono">{"•".repeat(24)}</span>
          </div>
          <div className="flex items-center justify-between rounded-lg border border-border bg-white/[0.02] p-3 text-xs">
            <span className="text-muted-foreground">GEMINI_API_KEY</span>
            <span className="font-mono">{"•".repeat(24)}</span>
          </div>
        </CardContent>
      </Card>

      <Button onClick={() => updateMutation.mutate()} disabled={updateMutation.isPending}>
        {updateMutation.isPending ? <Loader2 className="animate-spin" /> : <Save />}
        Save changes
      </Button>
    </>
  );
}

function MembersPanel({ workspaceId, canManage }: { workspaceId: string; canManage: boolean }) {
  const queryClient = useQueryClient();
  const [adding, setAdding] = useState(false);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("member");

  const members = useQuery({ queryKey: ["members", workspaceId], queryFn: () => api.workspaces.members(workspaceId) });

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["members", workspaceId] });

  const addMutation = useMutation({
    mutationFn: () => api.workspaces.addMember(workspaceId, { email, role }),
    onSuccess: () => {
      toast.success("Member added");
      setAdding(false);
      setEmail("");
      invalidate();
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Failed to add member"),
  });

  const roleMutation = useMutation({
    mutationFn: ({ memberId, newRole }: { memberId: string; newRole: string }) =>
      api.workspaces.updateMemberRole(workspaceId, memberId, newRole),
    onSuccess: () => {
      toast.success("Role updated");
      invalidate();
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Failed to update role"),
  });

  const removeMutation = useMutation({
    mutationFn: (memberId: string) => api.workspaces.removeMember(workspaceId, memberId),
    onSuccess: () => {
      toast.success("Member removed");
      invalidate();
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Failed to remove member"),
  });

  return (
    <Card>
      <CardHeader className="flex-row items-center justify-between space-y-0">
        <div className="flex items-center gap-2">
          <Users className="size-4 text-primary" />
          <div>
            <CardTitle>Members</CardTitle>
            <CardDescription>
              {canManage ? "Add existing FlowMind AI accounts to this workspace." : "Only owners and admins can manage members."}
            </CardDescription>
          </div>
        </div>
        {canManage && (
          <Button size="sm" onClick={() => setAdding(true)}>
            <Plus /> Add member
          </Button>
        )}
      </CardHeader>
      <CardContent className="space-y-2">
        {members.isLoading && <Skeleton className="h-32" />}
        {members.data?.map((member) => (
          <div key={member.id} className="flex items-center justify-between rounded-lg border border-border bg-white/[0.02] p-3">
            <div className="flex items-center gap-3">
              <div className="flex size-8 items-center justify-center rounded-full bg-gradient-to-br from-primary to-purple-500 text-xs font-semibold text-white">
                {member.full_name.slice(0, 1).toUpperCase()}
              </div>
              <div>
                <p className="text-sm font-medium">{member.full_name}</p>
                <p className="text-xs text-muted-foreground">{member.email}</p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-[11px] text-muted-foreground">{formatRelativeTime(member.created_at)}</span>
              {canManage ? (
                <Select value={member.role} onValueChange={(v) => roleMutation.mutate({ memberId: member.id, newRole: v })}>
                  <SelectTrigger className="w-28">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {ROLES.map((r) => (
                      <SelectItem key={r} value={r}>
                        {r}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              ) : (
                <Badge variant="secondary" className="capitalize">{member.role}</Badge>
              )}
              {canManage && (
                <Button
                  size="icon"
                  variant="ghost"
                  className="size-8 text-destructive hover:text-destructive"
                  onClick={() => removeMutation.mutate(member.id)}
                >
                  <Trash2 className="size-3.5" />
                </Button>
              )}
            </div>
          </div>
        ))}
      </CardContent>

      <Dialog open={adding} onOpenChange={setAdding}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add member</DialogTitle>
            <DialogDescription>They need an existing FlowMind AI account — this doesn&rsquo;t send an email invite.</DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="member-email">Email</Label>
              <Input id="member-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="teammate@company.com" />
            </div>
            <div className="space-y-1.5">
              <Label>Role</Label>
              <Select value={role} onValueChange={setRole}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {ROLES.map((r) => (
                    <SelectItem key={r} value={r}>
                      {r}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setAdding(false)}>
              Cancel
            </Button>
            <Button onClick={() => addMutation.mutate()} disabled={!email || addMutation.isPending}>
              {addMutation.isPending && <Loader2 className="animate-spin" />}
              Add
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
