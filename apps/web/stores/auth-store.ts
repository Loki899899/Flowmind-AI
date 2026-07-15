"use client";

import { useSyncExternalStore } from "react";
import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { User, Workspace } from "@/lib/types";

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  user: User | null;
  workspaces: Workspace[];
  activeWorkspaceId: string | null;
  setSession: (accessToken: string, refreshToken: string) => void;
  setProfile: (user: User, workspaces: Workspace[]) => void;
  setActiveWorkspace: (workspaceId: string) => void;
  logout: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      accessToken: null,
      refreshToken: null,
      user: null,
      workspaces: [],
      activeWorkspaceId: null,
      setSession: (accessToken, refreshToken) => set({ accessToken, refreshToken }),
      setProfile: (user, workspaces) =>
        set((state) => ({
          user,
          workspaces,
          activeWorkspaceId: state.activeWorkspaceId ?? workspaces[0]?.id ?? null,
        })),
      setActiveWorkspace: (workspaceId) => set({ activeWorkspaceId: workspaceId }),
      logout: () =>
        set({ accessToken: null, refreshToken: null, user: null, workspaces: [], activeWorkspaceId: null }),
    }),
    { name: "flowmind-auth" }
  )
);

export function activeWorkspace(state: AuthState): Workspace | undefined {
  return state.workspaces.find((w) => w.id === state.activeWorkspaceId);
}

/** zustand's persist middleware rehydrates from localStorage asynchronously
 * (deliberately, to avoid SSR/CSR mismatches) — reading accessToken before
 * hydration finishes sees a false "logged out" state. Auth guards must wait
 * for this before deciding whether to redirect.
 *
 * Built on useSyncExternalStore rather than useState+useEffect: hydration
 * can finish via a microtask before an effect gets a chance to subscribe,
 * and a plain onFinishHydration listener registered in an effect would miss
 * that event forever. useSyncExternalStore re-checks the snapshot immediately
 * after subscribing specifically to close that race. */
export function useAuthHydrated(): boolean {
  return useSyncExternalStore(
    (onChange) => useAuthStore.persist.onFinishHydration(onChange),
    () => useAuthStore.persist.hasHydrated(),
    () => false
  );
}
