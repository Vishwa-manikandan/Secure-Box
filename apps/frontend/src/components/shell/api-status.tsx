"use client";

import { useEffect, useState } from "react";

import { cn } from "@/lib/utils";

type Status = "checking" | "online" | "offline";

const LABELS: Record<Status, string> = {
  checking: "Checking API",
  online: "API online",
  offline: "API offline",
};

export function ApiStatus() {
  const [status, setStatus] = useState<Status>("checking");

  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 4000);

    fetch("/api/securebox/health", { cache: "no-store", signal: controller.signal })
      .then((response) => setStatus(response.ok ? "online" : "offline"))
      .catch(() => setStatus("offline"))
      .finally(() => window.clearTimeout(timeout));

    return () => {
      window.clearTimeout(timeout);
      controller.abort();
    };
  }, []);

  return (
    <span
      className="flex items-center gap-1.5 text-[10.5px] text-muted-foreground"
      title="Checks the local Securebox API through the application proxy"
    >
      <span
        aria-hidden
        className={cn(
          "h-1.5 w-1.5 rounded-full",
          status === "online" && "bg-emerald-400",
          status === "offline" && "bg-amber-400",
          status === "checking" && "animate-pulse bg-muted-foreground",
        )}
      />
      {LABELS[status]}
    </span>
  );
}
