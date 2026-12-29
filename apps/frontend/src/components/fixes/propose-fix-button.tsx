"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { Fix } from "@/lib/api";
import { api, ApiError, messageOf } from "@/lib/client";

export function ProposeFixButton({
  scanId,
  fingerprint,
}: {
  scanId: string;
  fingerprint: string;
}) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function propose() {
    setPending(true);
    setError(null);
    try {
      const fix = await api<Fix>("/remediations", {
        method: "POST",
        json: { scan_id: scanId, fingerprint },
      });
      router.push(`/fixes/${fix.id}`);
    } catch (reason) {
      const existing = reason instanceof ApiError ? reason.details?.remediationId : null;
      if (typeof existing === "string") {
        router.push(`/fixes/${existing}`);
        return;
      }
      setError(messageOf(reason));
      setPending(false);
    }
  }

  return (
    <span className="flex shrink-0 flex-col items-end gap-1">
      <Button size="sm" disabled={pending} onClick={propose}>
        {pending ? <Loader2 className="animate-spin" aria-hidden /> : null}
        Fix
      </Button>
      {error ? (
        <span role="alert" className="max-w-48 text-right text-xs leading-4 text-red-800">
          {error}
        </span>
      ) : null}
    </span>
  );
}
