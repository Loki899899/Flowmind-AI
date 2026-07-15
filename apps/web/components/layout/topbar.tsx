"use client";

import { useRouter } from "next/navigation";
import { Search, ChevronDown, LogOut, User as UserIcon } from "lucide-react";
import { api } from "@/lib/api";
import { useAuthStore } from "@/stores/auth-store";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Badge } from "@/components/ui/badge";

export function Topbar({ onOpenPalette }: { onOpenPalette: () => void }) {
  const router = useRouter();
  const user = useAuthStore((s) => s.user);
  const workspaces = useAuthStore((s) => s.workspaces);
  const activeWorkspaceId = useAuthStore((s) => s.activeWorkspaceId);
  const setActiveWorkspace = useAuthStore((s) => s.setActiveWorkspace);
  const logout = useAuthStore((s) => s.logout);
  const refreshToken = useAuthStore((s) => s.refreshToken);
  const activeWorkspace = workspaces.find((w) => w.id === activeWorkspaceId);

  async function handleSignOut() {
    if (refreshToken) {
      try {
        await api.auth.logout(refreshToken);
      } catch {
        // best-effort — still clear local session even if the server call fails
      }
    }
    logout();
    router.push("/login");
  }

  return (
    <header className="flex h-14 shrink-0 items-center justify-between border-b border-border bg-black/20 px-5">
      <div className="flex items-center gap-3">
        <DropdownMenu>
          <DropdownMenuTrigger className="flex items-center gap-2 rounded-md border border-border bg-white/[0.02] px-2.5 py-1.5 text-xs font-medium hover:bg-white/5">
            {activeWorkspace?.name ?? "Select workspace"}
            <Badge variant="secondary" className="capitalize">{activeWorkspace?.plan}</Badge>
            <ChevronDown className="size-3.5 opacity-60" />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="start">
            <DropdownMenuLabel>Workspaces</DropdownMenuLabel>
            {workspaces.map((w) => (
              <DropdownMenuItem key={w.id} onSelect={() => setActiveWorkspace(w.id)}>
                {w.name}
                {w.id === activeWorkspaceId && <span className="ml-auto text-primary">✓</span>}
              </DropdownMenuItem>
            ))}
          </DropdownMenuContent>
        </DropdownMenu>

        <button
          onClick={onOpenPalette}
          className="flex items-center gap-2 rounded-md border border-border bg-white/[0.02] px-3 py-1.5 text-xs text-muted-foreground hover:bg-white/5"
        >
          <Search className="size-3.5" />
          Search or jump to...
          <kbd className="ml-4 rounded border border-border bg-white/5 px-1.5 py-0.5 text-[10px]">⌘K</kbd>
        </button>
      </div>

      <DropdownMenu>
        <DropdownMenuTrigger className="flex items-center gap-2 rounded-full pr-1">
          <div className="flex size-7 items-center justify-center rounded-full bg-gradient-to-br from-primary to-purple-500 text-[11px] font-semibold text-white">
            {user?.full_name?.slice(0, 1).toUpperCase() ?? "U"}
          </div>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuLabel>{user?.full_name}</DropdownMenuLabel>
          <p className="px-2 pb-1.5 text-[11px] text-muted-foreground">{user?.email}</p>
          <DropdownMenuSeparator />
          <DropdownMenuItem onSelect={() => router.push("/profile")}>
            <UserIcon className="size-3.5" /> Profile
          </DropdownMenuItem>
          <DropdownMenuItem onSelect={handleSignOut}>
            <LogOut className="size-3.5" /> Sign out
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </header>
  );
}
