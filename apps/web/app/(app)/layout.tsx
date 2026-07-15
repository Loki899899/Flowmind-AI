"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Sidebar } from "@/components/layout/sidebar";
import { Topbar } from "@/components/layout/topbar";
import { CommandPalette } from "@/components/layout/command-palette";
import { useAuthStore, useAuthHydrated } from "@/stores/auth-store";
import { api } from "@/lib/api";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const hydrated = useAuthHydrated();
  const accessToken = useAuthStore((s) => s.accessToken);
  const user = useAuthStore((s) => s.user);
  const setProfile = useAuthStore((s) => s.setProfile);
  const [paletteOpen, setPaletteOpen] = useState(false);

  const meQuery = useQuery({
    queryKey: ["me"],
    queryFn: api.auth.me,
    enabled: hydrated && !!accessToken && !user,
    retry: false,
  });

  useEffect(() => {
    if (!hydrated) return; // wait for the persisted session to rehydrate before judging it absent
    if (!accessToken || meQuery.isError) {
      router.replace("/login");
      return;
    }
    if (meQuery.data) {
      setProfile(meQuery.data.user, meQuery.data.workspaces);
    }
  }, [hydrated, accessToken, meQuery.data, meQuery.isError, router, setProfile]);

  const ready = hydrated && !!accessToken && (!!user || !!meQuery.data);

  if (!ready) {
    return (
      <div className="flex flex-1 items-center justify-center">
        <div className="size-8 animate-spin rounded-full border-2 border-primary border-t-transparent" />
      </div>
    );
  }

  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar />
      <div className="flex flex-1 flex-col overflow-hidden">
        <Topbar onOpenPalette={() => setPaletteOpen(true)} />
        <main className="flex-1 overflow-y-auto p-6">{children}</main>
      </div>
      <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
    </div>
  );
}
