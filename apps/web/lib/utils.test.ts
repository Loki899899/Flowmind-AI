import { describe, it, expect } from "vitest";
import { cn, formatDate, formatRelativeTime, formatMs, formatUsd, titleCase } from "./utils";

describe("cn", () => {
  it("merges class names and resolves tailwind conflicts", () => {
    expect(cn("px-2", "px-4")).toBe("px-4");
  });

  it("drops falsy values", () => {
    expect(cn("a", false, undefined, null, "b")).toBe("a b");
  });
});

describe("formatDate", () => {
  it("returns em dash for null/undefined", () => {
    expect(formatDate(null)).toBe("—");
    expect(formatDate(undefined)).toBe("—");
  });

  it("formats a valid ISO string", () => {
    const result = formatDate("2026-07-12T10:00:00Z");
    expect(result).not.toBe("—");
    expect(result.length).toBeGreaterThan(0);
  });
});

describe("formatRelativeTime", () => {
  it("returns em dash for null", () => {
    expect(formatRelativeTime(null)).toBe("—");
  });

  it("returns 'just now' for a timestamp seconds ago", () => {
    const now = new Date().toISOString();
    expect(formatRelativeTime(now)).toBe("just now");
  });

  it("returns minutes-ago format", () => {
    const fiveMinAgo = new Date(Date.now() - 5 * 60 * 1000).toISOString();
    expect(formatRelativeTime(fiveMinAgo)).toBe("5m ago");
  });

  it("returns hours-ago format", () => {
    const threeHoursAgo = new Date(Date.now() - 3 * 60 * 60 * 1000).toISOString();
    expect(formatRelativeTime(threeHoursAgo)).toBe("3h ago");
  });

  it("returns days-ago format", () => {
    const twoDaysAgo = new Date(Date.now() - 2 * 24 * 60 * 60 * 1000).toISOString();
    expect(formatRelativeTime(twoDaysAgo)).toBe("2d ago");
  });
});

describe("formatMs", () => {
  it("returns em dash for null/undefined", () => {
    expect(formatMs(null)).toBe("—");
    expect(formatMs(undefined)).toBe("—");
  });

  it("formats sub-second values in ms", () => {
    expect(formatMs(450)).toBe("450ms");
  });

  it("formats values over a second in seconds", () => {
    expect(formatMs(1500)).toBe("1.50s");
  });
});

describe("formatUsd", () => {
  it("returns $0.00 for null/undefined", () => {
    expect(formatUsd(null)).toBe("$0.00");
    expect(formatUsd(undefined)).toBe("$0.00");
  });

  it("uses 2 decimals for values >= 1", () => {
    expect(formatUsd(18.4)).toBe("$18.40");
  });

  it("uses 4 decimals for sub-dollar values (token costs are often fractions of a cent)", () => {
    expect(formatUsd(0.002878)).toBe("$0.0029");
  });
});

describe("titleCase", () => {
  it("capitalizes each underscore-separated word", () => {
    expect(titleCase("feature_request")).toBe("Feature Request");
  });

  it("capitalizes each space-separated word", () => {
    expect(titleCase("waiting approval")).toBe("Waiting Approval");
  });

  it("handles a single word", () => {
    expect(titleCase("succeeded")).toBe("Succeeded");
  });
});
