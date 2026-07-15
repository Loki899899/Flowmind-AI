"use client";

import { useEffect } from "react";

// Catches errors thrown by the root layout itself (or anything not caught by
// a nested error.tsx). Next.js requires this to render its own <html>/<body>
// since it fully replaces the root layout when it activates.
export default function GlobalError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error("Unhandled error in root layout:", error);
  }, [error]);

  return (
    <html lang="en" className="dark h-full">
      <body
        style={{
          margin: 0,
          minHeight: "100vh",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          background: "#0a0a0f",
          color: "#e8e8ec",
          fontFamily: "ui-sans-serif, system-ui, sans-serif",
        }}
      >
        <div style={{ textAlign: "center", maxWidth: 420, padding: 24 }}>
          <div
            style={{
              width: 48,
              height: 48,
              margin: "0 auto 16px",
              borderRadius: 12,
              background: "rgba(228,0,122,0.15)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontSize: 22,
            }}
          >
            ⚠
          </div>
          <h1 style={{ fontSize: 18, fontWeight: 600, margin: "0 0 8px" }}>Something broke</h1>
          <p style={{ fontSize: 13, color: "#8b8b96", margin: "0 0 20px" }}>
            The app hit an unrecoverable error. This has been logged to the console.
          </p>
          <button
            onClick={reset}
            style={{
              background: "#e4007a",
              color: "#fff",
              border: "none",
              borderRadius: 8,
              padding: "8px 20px",
              fontSize: 13,
              fontWeight: 500,
              cursor: "pointer",
            }}
          >
            Try again
          </button>
        </div>
      </body>
    </html>
  );
}
