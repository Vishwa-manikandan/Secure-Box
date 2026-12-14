"use client";

import { AlertTriangle } from "lucide-react";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";

export default function ErrorBoundary({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="rounded-lg border border-border bg-surface">
      <EmptyState
        icon={AlertTriangle}
        title="Something went wrong"
        description="The page could not be rendered. Retry the request; if it keeps failing, check the server logs."
        action={<Button onClick={reset}>Try again</Button>}
      />
      {error.digest ? (
        <p className="border-t border-border px-4 py-2 text-center font-mono text-[10px] text-muted-foreground">
          Reference: {error.digest}
        </p>
      ) : null}
    </div>
  );
}
