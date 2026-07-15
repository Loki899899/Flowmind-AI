"use client";

import { useEffect } from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

export default function ErrorBoundary({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error("Unhandled error:", error);
  }, [error]);

  return (
    <div className="flex flex-1 items-center justify-center p-4">
      <Card className="w-full max-w-sm p-8 text-center">
        <div className="mx-auto mb-4 flex size-12 items-center justify-center rounded-xl bg-destructive/15 text-destructive">
          <AlertTriangle className="size-5" />
        </div>
        <h1 className="text-base font-semibold">Something went wrong</h1>
        <p className="mt-2 text-xs text-muted-foreground">
          {error.message || "An unexpected error occurred."}
        </p>
        <Button className="mt-6 w-full" onClick={reset}>
          <RotateCcw className="size-3.5" /> Try again
        </Button>
      </Card>
    </div>
  );
}
