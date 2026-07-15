"use client";

import { ShieldCheck, Mail, Building2 } from "lucide-react";
import { useAuthStore } from "@/stores/auth-store";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export default function ProfilePage() {
  const user = useAuthStore((s) => s.user);
  const workspaces = useAuthStore((s) => s.workspaces);
  const activeWorkspaceId = useAuthStore((s) => s.activeWorkspaceId);

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Profile</h1>
        <p className="text-sm text-muted-foreground">Your account details across FlowMind AI.</p>
      </div>

      <Card className="p-6">
        <div className="flex items-center gap-4">
          <div className="flex size-14 items-center justify-center rounded-full bg-gradient-to-br from-primary to-purple-500 text-xl font-semibold text-white">
            {user?.full_name?.slice(0, 1).toUpperCase() ?? "U"}
          </div>
          <div>
            <p className="text-base font-semibold">{user?.full_name}</p>
            <p className="flex items-center gap-1.5 text-sm text-muted-foreground">
              <Mail className="size-3.5" /> {user?.email}
            </p>
          </div>
          {user?.is_superuser && (
            <Badge variant="success" className="ml-auto">
              <ShieldCheck className="size-3" /> Superuser
            </Badge>
          )}
        </div>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Building2 className="size-4 text-primary" />
            <CardTitle>Workspaces</CardTitle>
          </div>
          <CardDescription>Workspaces you&rsquo;re a member of, and your role in each.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-2">
          {workspaces.map((w) => (
            <div key={w.id} className="flex items-center justify-between rounded-lg border border-border bg-white/[0.02] p-3">
              <div>
                <p className="text-sm font-medium">
                  {w.name}
                  {w.id === activeWorkspaceId && <span className="ml-2 text-[10px] text-primary">active</span>}
                </p>
                <p className="text-xs text-muted-foreground">{w.slug}</p>
              </div>
              <Badge variant="secondary" className="capitalize">{w.role}</Badge>
            </div>
          ))}
        </CardContent>
      </Card>

      <p className="text-xs text-muted-foreground">
        Editing name/email isn&rsquo;t wired to the API yet — this page mirrors what <code className="text-accent-foreground">GET /auth/me</code> returns.
      </p>
    </div>
  );
}
