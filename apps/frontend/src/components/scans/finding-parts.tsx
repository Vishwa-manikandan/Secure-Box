"use client";

import * as Menu from "@radix-ui/react-dropdown-menu";
import { useState } from "react";
import { ExternalLink, EyeOff, Loader2, Undo2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { SeverityPill } from "@/components/ui/primitives";
import type { FindingRow } from "@/lib/api";
import { api, messageOf } from "@/lib/client";

const REASONS = [
  { id: "false_positive", label: "It is a false alarm" },
  { id: "test_code", label: "It is only test or sample code" },
  { id: "accepted", label: "We know and accept the risk" },
];

/** Leave a finding out of counts, scores and later scans, or bring it back. */
export function IgnoreFinding({
  scanId,
  finding,
  onChange,
}: {
  scanId: string;
  finding: FindingRow;
  onChange: (message: string) => void;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function change(reason: string | null) {
    setPending(true);
    setError(null);
    try {
      await api(`/scans/${scanId}/findings/${finding.fingerprint}/dismiss`, {
        method: reason ? "POST" : "DELETE",
        json: reason ? { reason } : undefined,
      });
      onChange(
        reason
          ? "Ignored. It no longer counts, here or in later scans. You can bring it back under “Ignored”."
          : "This finding counts again.",
      );
    } catch (failure) {
      setError(messageOf(failure));
      setPending(false);
    }
  }

  const spinner = <Loader2 className="animate-spin" aria-hidden />;
  return (
    <span className="flex flex-col items-start gap-1">
      {finding.dismissed ? (
        <Button variant="soft" size="sm" disabled={pending} onClick={() => void change(null)}>
          {pending ? spinner : <Undo2 aria-hidden />}
          Stop ignoring
        </Button>
      ) : (
        <Menu.Root>
          <Menu.Trigger asChild>
            <Button variant="soft" size="sm" disabled={pending}>
              {pending ? spinner : <EyeOff aria-hidden />}
              Ignore
            </Button>
          </Menu.Trigger>
          <Menu.Portal>
            <Menu.Content
              sideOffset={8}
              align="end"
              collisionPadding={16}
              className="z-50 w-64 rounded-[20px] border border-white bg-white p-1.5 shadow-overlay"
            >
              <Menu.Label className="px-3 pb-1 pt-2 text-xs text-muted">Why is this no problem?</Menu.Label>
              {REASONS.map((reason) => (
                <Menu.Item
                  key={reason.id}
                  onSelect={() => void change(reason.id)}
                  className="cursor-pointer rounded-xl px-3 py-2.5 text-sm outline-none data-[highlighted]:bg-fill"
                >
                  {reason.label}
                </Menu.Item>
              ))}
            </Menu.Content>
          </Menu.Portal>
        </Menu.Root>
      )}
      {error ? (
        <span role="alert" className="max-w-48 text-xs leading-4 text-red-800">{error}</span>
      ) : null}
    </span>
  );
}

/** Which version is installed, which one is safe, and what is known about it. */
export function PackageDetails({ finding }: { finding: FindingRow }) {
  const { details } = finding;
  if (!details) return null;
  return (
    <div className="mt-4">
      <dl className="flex flex-wrap gap-x-10 gap-y-3">
        <div>
          <dt className="text-xs text-muted">Installed</dt>
          <dd className="font-mono [overflow-wrap:anywhere]">{details.package} {details.version}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Safe from</dt>
          <dd className="font-mono">{details.fixed_version ?? "No fixed version yet"}</dd>
        </div>
      </dl>
      <p className="mb-1 mt-4 font-medium">Known problems</p>
      <ul className="divide-y divide-line">
        {details.advisories.map((advisory) => (
          <li key={advisory.id} className="flex items-start justify-between gap-3 py-2.5">
            <span className="min-w-0">
              <span className="block leading-5 [overflow-wrap:anywhere]">{advisory.summary || advisory.name}</span>
              <a
                href={`https://osv.dev/vulnerability/${encodeURIComponent(advisory.id)}`}
                target="_blank"
                rel="noreferrer"
                className="mt-0.5 inline-flex items-center gap-1 text-xs text-muted underline underline-offset-2 hover:text-ink"
              >
                {advisory.name}
                <ExternalLink className="h-3 w-3" aria-hidden />
              </a>
            </span>
            <SeverityPill severity={advisory.severity} />
          </li>
        ))}
      </ul>
    </div>
  );
}
