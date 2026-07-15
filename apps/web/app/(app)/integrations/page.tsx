"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Mail,
  MessageSquare,
  Kanban,
  Users,
  Database,
  Globe,
  Webhook as WebhookIcon,
  LifeBuoy,
  Calendar,
  Receipt,
  Loader2,
  CheckCircle2,
  XCircle,
  Plug,
} from "lucide-react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";
import type { Integration } from "@/lib/types";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/ui/status-badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const PROVIDER_ICONS: Record<string, React.ElementType> = {
  gmail: Mail,
  slack: MessageSquare,
  jira: Kanban,
  crm: Users,
  postgres: Database,
  rest_api: Globe,
  webhook: WebhookIcon,
  zendesk: LifeBuoy,
  calendar: Calendar,
  billing: Receipt,
};

// The 4 providers with a real API — each needs its own credential shape.
// Everything else stays a single generic "API key" field (still simulated).
const REAL_PROVIDER_FIELDS: Record<string, { key: string; label: string; placeholder: string; type?: string }[]> = {
  gmail: [
    { key: "email", label: "Gmail address", placeholder: "you@gmail.com" },
    { key: "app_password", label: "App password", placeholder: "16-character app password", type: "password" },
  ],
  slack: [{ key: "webhook_url", label: "Incoming webhook URL", placeholder: "https://hooks.slack.com/services/..." }],
  jira: [
    { key: "domain", label: "Domain", placeholder: "yourcompany.atlassian.net" },
    { key: "email", label: "Email", placeholder: "you@company.com" },
    { key: "api_token", label: "API token", placeholder: "Jira API token", type: "password" },
    { key: "default_project_key", label: "Default project key", placeholder: "SUP" },
  ],
  zendesk: [
    { key: "subdomain", label: "Subdomain", placeholder: "yourcompany" },
    { key: "email", label: "Email", placeholder: "you@company.com" },
    { key: "api_token", label: "API token", placeholder: "Zendesk API token", type: "password" },
  ],
};

export default function IntegrationsPage() {
  const queryClient = useQueryClient();
  const [configuring, setConfiguring] = useState<{ provider: string; name: string } | null>(null);
  const [apiKey, setApiKey] = useState("");
  const [realConfig, setRealConfig] = useState<Record<string, string>>({});

  const catalog = useQuery({ queryKey: ["integrations-catalog"], queryFn: api.integrations.catalog });
  const integrations = useQuery({ queryKey: ["integrations"], queryFn: api.integrations.list });

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["integrations"] });

  const createMutation = useMutation({
    mutationFn: (payload: { provider: string; name: string; config: Record<string, unknown> }) =>
      api.integrations.create(payload),
    onSuccess: async (integration) => {
      await connectMutation.mutateAsync(integration.id);
      invalidate();
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Failed to create integration"),
  });

  const connectMutation = useMutation({
    mutationFn: (id: string) => api.integrations.connect(id),
    onSuccess: (integration) => {
      if (integration.status === "connected") {
        toast.success(`${integration.name} connected`);
      } else {
        toast.error(integration.last_error ?? `Failed to connect ${integration.name}`);
      }
      invalidate();
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Connection failed"),
  });

  const disconnectMutation = useMutation({
    mutationFn: (id: string) => api.integrations.disconnect(id),
    onSuccess: () => {
      toast.success("Disconnected");
      invalidate();
    },
  });

  const testMutation = useMutation({
    mutationFn: (id: string) => api.integrations.test(id),
    onSuccess: (result) => {
      if (result.success) toast.success(`${result.message} (${result.latency_ms}ms)`);
      else toast.error(result.message);
    },
  });

  const byProvider = new Map<string, Integration>();
  integrations.data?.forEach((i) => byProvider.set(i.provider, i));

  function handleConnectClick(provider: string, name: string) {
    const existing = byProvider.get(provider);
    if (existing) {
      connectMutation.mutate(existing.id);
    } else {
      setConfiguring({ provider, name });
      setApiKey("");
      setRealConfig({});
    }
  }

  const realFields = configuring ? REAL_PROVIDER_FIELDS[configuring.provider] : undefined;

  function submitConfigure() {
    if (!configuring) return;
    const config = realFields
      ? Object.fromEntries(Object.entries(realConfig).filter(([, v]) => v))
      : apiKey
        ? { api_key: apiKey }
        : { connected_demo: true };
    createMutation.mutate({
      provider: configuring.provider,
      name: configuring.name,
      config,
    });
    setConfiguring(null);
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Integrations</h1>
        <p className="text-sm text-muted-foreground">
          Connect enterprise systems. Gmail, Slack, Jira, and Zendesk place real API calls when configured with real
          credentials — everything else here is simulated.
        </p>
      </div>

      {catalog.isLoading || integrations.isLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-56" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Object.entries(catalog.data ?? {}).map(([provider, entry], i) => {
            const Icon = PROVIDER_ICONS[provider] ?? Plug;
            const existing = byProvider.get(provider);
            const status = existing?.status ?? "disconnected";
            const isConnected = status === "connected";
            return (
              <motion.div key={provider} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.03 }}>
                <Card className="flex h-full flex-col p-5">
                  <div className="flex items-start justify-between">
                    <div className="flex size-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                      <Icon className="size-5" />
                    </div>
                    <StatusBadge status={status} />
                  </div>
                  <h3 className="mt-3 text-sm font-semibold">{entry.name}</h3>
                  <p className="mt-1 flex-1 text-xs text-muted-foreground">{entry.description}</p>

                  {entry.supported_tools.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-1">
                      {entry.supported_tools.map((tool) => (
                        <span key={tool} className="rounded border border-border bg-white/[0.02] px-1.5 py-0.5 text-[10px] text-muted-foreground">
                          {tool}
                        </span>
                      ))}
                    </div>
                  )}

                  {existing?.webhook_url && (
                    <p className="mt-3 truncate rounded bg-black/30 px-2 py-1 font-mono text-[10px] text-muted-foreground">
                      {existing.webhook_url}
                    </p>
                  )}

                  <div className="mt-4 flex gap-2">
                    {isConnected ? (
                      <>
                        <Button
                          size="sm"
                          variant="outline"
                          className="flex-1"
                          onClick={() => existing && testMutation.mutate(existing.id)}
                          disabled={testMutation.isPending}
                        >
                          {testMutation.isPending ? <Loader2 className="animate-spin" /> : <CheckCircle2 />}
                          Test
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="flex-1 text-destructive hover:text-destructive"
                          onClick={() => existing && disconnectMutation.mutate(existing.id)}
                        >
                          <XCircle /> Disconnect
                        </Button>
                      </>
                    ) : (
                      <Button
                        size="sm"
                        className="w-full"
                        onClick={() => handleConnectClick(provider, entry.name)}
                        disabled={connectMutation.isPending || createMutation.isPending}
                      >
                        {connectMutation.isPending || createMutation.isPending ? (
                          <Loader2 className="animate-spin" />
                        ) : (
                          <Plug />
                        )}
                        Connect
                      </Button>
                    )}
                  </div>
                </Card>
              </motion.div>
            );
          })}
        </div>
      )}

      <Dialog open={!!configuring} onOpenChange={(v) => !v && setConfiguring(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Connect {configuring?.name}</DialogTitle>
            <DialogDescription>
              {realFields
                ? "These credentials place real API calls — nothing is simulated for this provider."
                : "Simulated OAuth / API key setup. No credentials leave this demo environment."}
            </DialogDescription>
          </DialogHeader>
          {realFields ? (
            <div className="space-y-3">
              {realFields.map((field) => (
                <div key={field.key} className="space-y-1.5">
                  <Label htmlFor={field.key}>{field.label}</Label>
                  <Input
                    id={field.key}
                    type={field.type ?? "text"}
                    value={realConfig[field.key] ?? ""}
                    onChange={(e) => setRealConfig((prev) => ({ ...prev, [field.key]: e.target.value }))}
                    placeholder={field.placeholder}
                  />
                </div>
              ))}
            </div>
          ) : (
            <div className="space-y-1.5">
              <Label htmlFor="apiKey">API Key (optional in demo mode)</Label>
              <Input id="apiKey" value={apiKey} onChange={(e) => setApiKey(e.target.value)} placeholder="sk-••••••••••" />
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfiguring(null)}>
              Cancel
            </Button>
            <Button onClick={submitConfigure}>Connect</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
