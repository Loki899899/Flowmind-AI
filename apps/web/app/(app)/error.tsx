"use client";

import { useEffect } from "react";
import Link from "next/link";
import { AlertTriangle, RotateCcw, LayoutDashboard } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

// Renders inside (app)/layout.tsx's <main> — Sidebar/Topbar stay mounted
// since the layout itself didn't error, only whatever page was active did.
export default function AppSegmentError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error("Unhandled error in app shell:", error);
  }, [error]);

  return (
    <div className="flex h-full min-h-96 items-center justify-center">
      <Card className="w-full max-w-md p-8 text-center">
        <div className="mx-auto mb-4 flex size-12 items-center justify-center rounded-xl bg-destructive/15 text-destructive">
          <AlertTriangle className="size-5" />
        </div>
        <h1 className="text-base font-semibold">This page hit an error</h1>
        <p className="mt-2 text-xs text-muted-foreground">
          {error.message || "An unexpected error occurred rendering this page."}
        </p>
        <div className="mt-6 flex justify-center gap-2">
          <Button variant="outline" asChild>
            <Link href="/dashboard">
              <LayoutDashboard className="size-3.5" /> Dashboard
            </Link>
          </Button>
          <Button onClick={reset}>
            <RotateCcw className="size-3.5" /> Try again
          </Button>
        </div>
      </Card>
    </div>
  );
}
