import { defineConfig } from "vitest/config";
import path from "node:path";

export default defineConfig({
  test: {
    // jsdom, not node: zustand's persist middleware touches window.localStorage
    // at module load time (it hydrates immediately), so importing the auth
    // store at all requires a DOM-like global environment. jsdom's default
    // "about:blank" origin disables localStorage entirely, hence the url.
    environment: "jsdom",
    environmentOptions: {
      jsdom: { url: "http://localhost" },
    },
    setupFiles: ["./vitest.setup.ts"],
    include: ["**/*.test.ts", "**/*.test.tsx"],
  },
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "."),
    },
  },
});
