"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/client";

export function CancelScan({ id }: { id: string }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  return (
    <Button
      variant="light"
      disabled={pending}
      onClick={async () => {
        setPending(true);
        // A scan that finished in the meantime simply shows its result.
        await api(`/scans/${id}/cancel`, { method: "POST" }).catch(() => undefined);
        router.refresh();
      }}
    >
      {pending ? "Stopping…" : "Stop scan"}
    </Button>
  );
}
