"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Command } from "cmdk";
import {
  LayoutDashboard,
  Plug,
  Workflow,
  PlayCircle,
  BookOpen,
  FileText,
  Gauge,
  BarChart3,
  Wrench,
  Radio,
  Settings,
  Plus,
} from "lucide-react";

const PAGES = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/workflows", label: "Workflows", icon: Workflow },
  { href: "/executions", label: "Executions", icon: PlayCircle },
  { href: "/integrations", label: "Integrations", icon: Plug },
  { href: "/knowledge", label: "Knowledge Base", icon: BookOpen },
  { href: "/prompts", label: "Prompt Library", icon: FileText },
  { href: "/tools", label: "Tools", icon: Wrench },
  { href: "/evaluations", label: "Evaluations", icon: Gauge },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/events", label: "Event Log", icon: Radio },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function CommandPalette({ open, onOpenChange }: { open: boolean; onOpenChange: (v: boolean) => void }) {
  const router = useRouter();

  useEffect(() => {
    function handler(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        onOpenChange(!open);
      }
      if (e.key === "Escape") onOpenChange(false);
    }
    document.addEventListener("keydown", handler);
    return () => document.removeEventListener("keydown", handler);
  }, [open, onOpenChange]);

  if (!open) return null;

  function go(href: string) {
    router.push(href);
    onOpenChange(false);
  }

  return (
    <div className="fixed inset-0 z-[100] flex items-start justify-center pt-[15vh]" onClick={() => onOpenChange(false)}>
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" />
      <Command
        onClick={(e) => e.stopPropagation()}
        className="relative w-full max-w-lg overflow-hidden rounded-xl glass-strong shadow-2xl"
      >
        <Command.Input
          autoFocus
          placeholder="Jump to a page, workflow, or action..."
          className="w-full border-b border-border bg-transparent px-4 py-3.5 text-sm outline-none placeholder:text-muted-foreground"
        />
        <Command.List className="max-h-80 overflow-y-auto p-2">
          <Command.Empty className="p-4 text-center text-xs text-muted-foreground">No results found.</Command.Empty>
          <Command.Group heading="Navigate" className="[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-[10px] [&_[cmdk-group-heading]]:uppercase [&_[cmdk-group-heading]]:tracking-wider [&_[cmdk-group-heading]]:text-muted-foreground/70">
            {PAGES.map((page) => (
              <Command.Item
                key={page.href}
                onSelect={() => go(page.href)}
                className="flex cursor-pointer items-center gap-2.5 rounded-md px-2.5 py-2 text-sm data-[selected=true]:bg-primary/15 data-[selected=true]:text-accent-foreground"
              >
                <page.icon className="size-4" />
                {page.label}
              </Command.Item>
            ))}
          </Command.Group>
          <Command.Group heading="Actions" className="[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-[10px] [&_[cmdk-group-heading]]:uppercase [&_[cmdk-group-heading]]:tracking-wider [&_[cmdk-group-heading]]:text-muted-foreground/70">
            <Command.Item
              onSelect={() => go("/workflows?new=1")}
              className="flex cursor-pointer items-center gap-2.5 rounded-md px-2.5 py-2 text-sm data-[selected=true]:bg-primary/15 data-[selected=true]:text-accent-foreground"
            >
              <Plus className="size-4" />
              Create new workflow
            </Command.Item>
          </Command.Group>
        </Command.List>
      </Command>
    </div>
  );
}
