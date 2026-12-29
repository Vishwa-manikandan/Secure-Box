"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Download, Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/primitives";
import type { Fix } from "@/lib/api";
import { api, messageOf } from "@/lib/client";

/** Approve, then apply to the private copy and check the result. */
async function approveAndCheck(id: string, approved = false): Promise<Fix> {
  if (!approved) await api<Fix>(`/remediations/${id}/approve`, { method: "POST" });
  return api<Fix>(`/remediations/${id}/apply`, { method: "POST" });
}

export function ApproveButton({ id }: { id: string }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function approve() {
    setPending(true);
    setError(null);
    try {
      await approveAndCheck(id);
      router.push(`/fixes/${id}`);
    } catch (reason) {
      setError(messageOf(reason));
      setPending(false);
    }
  }

  return (
    <>
      <Button disabled={pending} onClick={approve}>
        {pending ? <Loader2 className="animate-spin" aria-hidden /> : null}
        Approve
      </Button>
      {error ? (
        <div className="order-last col-span-2">
          <Notice>{error}</Notice>
        </div>
      ) : null}
    </>
  );
}

export function FixActions({ fix }: { fix: Fix }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(action: () => Promise<Fix>) {
    setPending(true);
    setError(null);
    try {
      const result = await action();
      if (result.id !== fix.id) router.push(`/fixes/${result.id}`);
    } catch (reason) {
      setError(messageOf(reason));
    } finally {
      setPending(false);
      router.refresh();
    }
  }

  function download() {
    const url = URL.createObjectURL(new Blob([fix.patch ?? ""], { type: "text/x-diff" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `securebox-${fix.rule_id.toLowerCase()}-${fix.id.slice(0, 8)}.patch`;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  const waiting = fix.status === "proposed" || fix.status === "approved";
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        {fix.patch && waiting ? (
          <Button
            disabled={pending}
            onClick={() => run(() => approveAndCheck(fix.id, fix.status === "approved"))}
          >
            {pending ? <Loader2 className="animate-spin" aria-hidden /> : null}
            {pending ? "Checking…" : "Approve and check"}
          </Button>
        ) : null}
        {fix.patch && fix.status !== "failed" && fix.status !== "rolled_back" ? (
          <Button variant={fix.status === "verified" ? "dark" : "light"} onClick={download}>
            <Download aria-hidden />
            Download patch
          </Button>
        ) : null}
        {fix.status === "verified" ? (
          <Button
            variant="light"
            disabled={pending}
            onClick={() => run(() => api<Fix>(`/remediations/${fix.id}/rollback`, { method: "POST" }))}
          >
            Undo approval
          </Button>
        ) : null}
        {fix.status === "failed" || fix.status === "rolled_back" ? (
          <Button
            disabled={pending}
            onClick={() =>
              run(() =>
                api<Fix>("/remediations", {
                  method: "POST",
                  json: { scan_id: fix.scan_id, fingerprint: fix.fingerprint },
                }),
              )
            }
          >
            Suggest again
          </Button>
        ) : null}
      </div>
      {error ? <Notice>{error}</Notice> : null}
    </div>
  );
}
