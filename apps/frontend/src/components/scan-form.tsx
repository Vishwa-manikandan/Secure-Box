"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Loader2, ScanLine } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export function ScanForm() {
  const router = useRouter();
  const [target, setTarget] = useState("");
  const [label, setLabel] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setPending(true);
    try {
      const response = await fetch("/api/securebox/scans?wait=1", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ target, label: label.trim() || null }),
      });
      const payload = (await response.json().catch(() => null)) as
        | { id?: string; error?: { message?: string } }
        | null;
      if (!response.ok || !payload?.id) {
        setError(payload?.error?.message ?? `Scan failed with HTTP ${response.status}.`);
        return;
      }
      router.push(`/scans/${payload.id}`);
    } catch {
      setError("Could not reach the Securebox API. Is the backend running?");
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4" aria-label="Start a scan">
      <div className="space-y-2">
        <label htmlFor="scan-target" className="text-sm font-medium">
          Repository path
        </label>
        <Input
          id="scan-target"
          name="target"
          value={target}
          onChange={(event) => setTarget(event.target.value)}
          placeholder="services/api"
          required
          autoComplete="off"
          spellCheck={false}
          className="font-mono text-[13px]"
          aria-describedby="scan-target-hint"
        />
        <p id="scan-target-hint" className="text-xs leading-relaxed text-muted-foreground">
          A file or directory inside the server&apos;s configured scan roots. Files are read,
          never executed.
        </p>
      </div>

      <div className="space-y-2">
        <label htmlFor="scan-label" className="text-sm font-medium">
          Label <span className="font-normal text-muted-foreground">(optional)</span>
        </label>
        <Input
          id="scan-label"
          name="label"
          value={label}
          onChange={(event) => setLabel(event.target.value)}
          placeholder="Release candidate"
          maxLength={120}
          autoComplete="off"
        />
      </div>

      {error ? (
        <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-red-300">
          {error}
        </p>
      ) : null}

      <Button type="submit" size="lg" className="w-full" disabled={pending || !target.trim()}>
        {pending ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
            Scanning…
          </>
        ) : (
          <>
            <ScanLine className="h-4 w-4" aria-hidden />
            Scan repository
          </>
        )}
      </Button>
    </form>
  );
}
