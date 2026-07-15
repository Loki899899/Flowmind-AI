"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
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
  ShieldCheck,
} from "lucide-react";
import { cn } from "@/lib/utils";

const NAV_SECTIONS = [
  {
    label: "Overview",
    items: [{ href: "/dashboard", label: "Dashboard", icon: LayoutDashboard }],
  },
  {
    label: "Automate",
    items: [
      { href: "/workflows", label: "Workflows", icon: Workflow },
      { href: "/executions", label: "Executions", icon: PlayCircle },
      { href: "/integrations", label: "Integrations", icon: Plug },
    ],
  },
  {
    label: "Intelligence",
    items: [
      { href: "/knowledge", label: "Knowledge Base", icon: BookOpen },
      { href: "/prompts", label: "Prompt Library", icon: FileText },
      { href: "/tools", label: "Tools", icon: Wrench },
      { href: "/evaluations", label: "Evaluations", icon: Gauge },
    ],
  },
  {
    label: "Insights",
    items: [
      { href: "/analytics", label: "Analytics", icon: BarChart3 },
      { href: "/events", label: "Event Log", icon: Radio },
      { href: "/audit-logs", label: "Audit Log", icon: ShieldCheck },
    ],
  },
  {
    label: "System",
    items: [{ href: "/settings", label: "Settings", icon: Settings }],
  },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="hidden w-60 shrink-0 flex-col border-r border-border bg-black/20 md:flex">
      <div className="flex h-14 items-center gap-2 px-5">
        <div className="flex size-7 items-center justify-center rounded-lg bg-primary glow-primary">
          <Workflow className="size-3.5 text-white" />
        </div>
        <span className="text-sm font-semibold text-gradient">FlowMind AI</span>
      </div>
      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-3">
        {NAV_SECTIONS.map((section) => (
          <div key={section.label}>
            <p className="px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground/70">
              {section.label}
            </p>
            <div className="space-y-0.5">
              {section.items.map((item) => {
                const active = pathname === item.href || pathname.startsWith(item.href + "/");
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={cn(
                      "flex items-center gap-2.5 rounded-md px-3 py-1.5 text-[13px] font-medium transition-colors",
                      active
                        ? "bg-primary/15 text-accent-foreground"
                        : "text-muted-foreground hover:bg-white/5 hover:text-foreground"
                    )}
                  >
                    <Icon className="size-4" />
                    {item.label}
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>
      <div className="border-t border-border p-3">
        <div className="rounded-lg border border-primary/20 bg-primary/5 p-3">
          <p className="text-[11px] font-medium text-foreground">⌘K Command Palette</p>
          <p className="mt-0.5 text-[10px] text-muted-foreground">Jump anywhere instantly</p>
        </div>
      </div>
    </aside>
  );
}
