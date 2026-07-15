"use client";

import { motion } from "framer-motion";
import {
  ClipboardList,
  Search,
  Brain,
  Wrench,
  ShieldCheck,
  MessageSquareText,
  Database,
  type LucideIcon,
} from "lucide-react";
import type { ExecutionStep } from "@/lib/types";
import { cn } from "@/lib/utils";

const AGENT_ORDER: { role: string; label: string; icon: LucideIcon }[] = [
  { role: "planner", label: "Planner", icon: ClipboardList },
  { role: "retriever", label: "Retriever", icon: Search },
  { role: "reasoning", label: "Reasoning", icon: Brain },
  { role: "tool_executor", label: "Tool Executor", icon: Wrench },
  { role: "reviewer", label: "Reviewer", icon: ShieldCheck },
  { role: "response_generator", label: "Response", icon: MessageSquareText },
  { role: "memory", label: "Memory", icon: Database },
];

type AggStatus = "idle" | "running" | "succeeded" | "failed";

function aggregate(steps: ExecutionStep[], role: string): AggStatus {
  const roleSteps = steps.filter((s) => s.agent_role === role);
  if (roleSteps.length === 0) return "idle";
  if (roleSteps.some((s) => s.status === "failed")) return "failed";
  if (roleSteps.some((s) => s.status === "pending" || s.status === "running" || s.status === "retrying")) return "running";
  return "succeeded";
}

const STATUS_STYLES: Record<AggStatus, string> = {
  idle: "border-white/10 bg-white/[0.02] text-muted-foreground",
  running: "border-warning bg-warning/10 text-warning",
  succeeded: "border-success bg-success/10 text-success",
  failed: "border-destructive bg-destructive/10 text-destructive",
};

export function AiTrace({ steps }: { steps: ExecutionStep[] }) {
  return (
    <div className="overflow-x-auto rounded-xl glass p-8">
      <div className="flex min-w-max items-center">
        {AGENT_ORDER.map((agent, i) => {
          const status = aggregate(steps, agent.role);
          const Icon = agent.icon;
          const prevStatus = i > 0 ? aggregate(steps, AGENT_ORDER[i - 1].role) : "succeeded";
          const edgeActive = prevStatus === "succeeded" && status !== "idle";
          return (
            <div key={agent.role} className="flex items-center">
              {i > 0 && (
                <div className="relative mx-1 h-0.5 w-14 overflow-hidden rounded bg-white/10">
                  <motion.div
                    initial={{ width: 0 }}
                    animate={{ width: edgeActive ? "100%" : 0 }}
                    transition={{ duration: 0.5 }}
                    className="absolute inset-y-0 left-0 bg-gradient-to-r from-primary to-purple-400"
                  />
                </div>
              )}
              <motion.div
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: status === "idle" ? 0.5 : 1, scale: 1 }}
                transition={{ duration: 0.3 }}
                className={cn("flex w-28 flex-col items-center gap-2 rounded-xl border p-3 text-center", STATUS_STYLES[status])}
              >
                <div className={cn("flex size-9 items-center justify-center rounded-full border", STATUS_STYLES[status])}>
                  {status === "running" ? (
                    <span className="pulse-dot"><Icon className="size-4" /></span>
                  ) : (
                    <Icon className="size-4" />
                  )}
                </div>
                <p className="text-[11px] font-medium leading-tight text-foreground">{agent.label}</p>
                <span className="text-[10px] capitalize opacity-80">{status}</span>
              </motion.div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
