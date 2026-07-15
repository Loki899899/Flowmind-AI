/**
 * Regression coverage for the token-refresh flow — this is the exact logic
 * that shipped broken once already (see conversation history: a corrupted
 * access token bounced the user to /login instead of transparently
 * refreshing). These tests exercise the real request()/refreshAccessToken()
 * code path via the public `api` object and a mocked fetch, not a
 * reimplementation of the logic.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api, ApiError } from "./api";
import { useAuthStore } from "@/stores/auth-store";

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

beforeEach(() => {
  useAuthStore.setState({
    accessToken: "initial-access-token",
    refreshToken: "initial-refresh-token",
    user: null,
    workspaces: [],
    activeWorkspaceId: null,
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
  useAuthStore.setState({ accessToken: null, refreshToken: null, user: null, workspaces: [], activeWorkspaceId: null });
});

describe("request() happy path", () => {
  it("returns data directly on a 200 without touching refresh", async () => {
    const fetchMock = vi.fn().mockResolvedValueOnce(jsonResponse(200, []));
    vi.stubGlobal("fetch", fetchMock);

    const result = await api.integrations.list();

    expect(result).toEqual([]);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});

describe("request() 401 -> refresh -> retry", () => {
  it("transparently refreshes and retries once on a 401", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(401, { detail: "expired" })) // original request
      .mockResolvedValueOnce(jsonResponse(200, { access_token: "new-access", refresh_token: "new-refresh" })) // refresh
      .mockResolvedValueOnce(jsonResponse(200, [{ id: "wf-1" }])); // retried request
    vi.stubGlobal("fetch", fetchMock);

    const result = await api.integrations.list();

    expect(result).toEqual([{ id: "wf-1" }]);
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock.mock.calls[1][0]).toContain("/auth/refresh");
    expect(useAuthStore.getState().accessToken).toBe("new-access");
    expect(useAuthStore.getState().refreshToken).toBe("new-refresh");
  });

  it("retries with the NEW access token, not the stale one", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(401, {}))
      .mockResolvedValueOnce(jsonResponse(200, { access_token: "fresh-token", refresh_token: "r2" }))
      .mockResolvedValueOnce(jsonResponse(200, []));
    vi.stubGlobal("fetch", fetchMock);

    await api.integrations.list();

    const retryCallHeaders = fetchMock.mock.calls[2][1].headers as Record<string, string>;
    expect(retryCallHeaders["Authorization"]).toBe("Bearer fresh-token");
  });

  it("logs out and surfaces the original 401 when refresh itself fails", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(401, { detail: "expired" }))
      .mockResolvedValueOnce(jsonResponse(401, { detail: "invalid refresh token" }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(api.integrations.list()).rejects.toBeInstanceOf(ApiError);
    expect(fetchMock).toHaveBeenCalledTimes(2); // original + failed refresh, no retry attempted
    expect(useAuthStore.getState().accessToken).toBeNull();
  });

  it("does not attempt to refresh when there is no refresh token at all", async () => {
    useAuthStore.setState({ refreshToken: null });
    const fetchMock = vi.fn().mockResolvedValueOnce(jsonResponse(401, {}));
    vi.stubGlobal("fetch", fetchMock);

    await expect(api.integrations.list()).rejects.toBeInstanceOf(ApiError);
    expect(fetchMock).toHaveBeenCalledTimes(1); // never even tries /auth/refresh
    expect(useAuthStore.getState().accessToken).toBeNull();
  });
});

describe("request() concurrent 401 dedup", () => {
  it("only calls /auth/refresh once for two requests that 401 at the same time", async () => {
    const fetchMock = vi.fn().mockImplementation((url: string, init?: { headers?: Record<string, string> }) => {
      if (url.includes("/auth/refresh")) {
        return Promise.resolve(jsonResponse(200, { access_token: "deduped-token", refresh_token: "r2" }));
      }
      // Any call still carrying the stale token 401s; once retried with the
      // refreshed token, it succeeds — independent of call ordering.
      const usingFreshToken = init?.headers?.Authorization === "Bearer deduped-token";
      return Promise.resolve(jsonResponse(usingFreshToken ? 200 : 401, usingFreshToken ? [] : {}));
    });
    vi.stubGlobal("fetch", fetchMock);

    await Promise.all([api.integrations.list(), api.workflows.list()]);

    const refreshCalls = fetchMock.mock.calls.filter((call: unknown[]) => (call[0] as string).includes("/auth/refresh"));
    expect(refreshCalls).toHaveLength(1);
  });
});
