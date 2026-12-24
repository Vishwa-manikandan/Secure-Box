"use client";

import * as Popover from "@radix-ui/react-popover";
import Link from "next/link";
import { useState } from "react";
import { Bell } from "lucide-react";

import { FixPill, ScanPill } from "@/components/ui/primitives";
import { Time } from "@/components/ui/time";
import { plural, type Overview } from "@/lib/api";
import { api, messageOf } from "@/lib/client";

export function Notifications({ attention }: { attention: boolean }) {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState(false);

  function onOpenChange(next: boolean) {
    setOpen(next);
    if (!next) return;
    setError(null);
    api<Overview>("/overview")
      .then(setOverview)
      .catch((reason: unknown) => setError(messageOf(reason)));
  }

  const row = "flex items-center gap-3 rounded-2xl px-3 py-2.5 hover:bg-fill";
  return (
    <Popover.Root open={open} onOpenChange={onOpenChange}>
      <Popover.Trigger
        aria-label={attention ? "Notifications, something needs you" : "Notifications"}
        className="relative grid h-12 w-12 shrink-0 place-items-center rounded-full bg-white shadow-pill hover:bg-fill"
      >
        <Bell className="h-[18px] w-[18px]" fill="currentColor" aria-hidden />
        {attention ? (
          <span className="absolute right-3 top-3 h-2.5 w-2.5 rounded-full border-2 border-white bg-red-600" />
        ) : null}
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          align="end"
          sideOffset={10}
          collisionPadding={16}
          className="z-50 w-[min(360px,calc(100vw-2rem))] rounded-card border border-white bg-white p-2 shadow-overlay"
        >
          <p className="px-3 pb-1.5 pt-2.5 text-base font-medium">Notifications</p>
          {error ? <p className="px-3 py-4 text-red-800">{error}</p> : null}
          {!overview && !error ? <p className="px-3 py-4 text-muted">Loading…</p> : null}
          {overview?.pending_fixes.map((fix) => (
            <Link key={fix.id} href={`/fixes/${fix.id}`} onClick={() => setOpen(false)} className={row}>
              <span className="min-w-0 flex-1">
                <span className="block truncate font-medium">{fix.title}</span>
                <span className="block truncate text-xs text-muted">{fix.project_name}</span>
              </span>
              <FixPill status={fix.status} />
            </Link>
          ))}
          {overview?.activity.slice(0, 5).map((scan) => (
            <Link key={scan.id} href={`/scans/${scan.id}`} onClick={() => setOpen(false)} className={row}>
              <span className="min-w-0 flex-1">
                <span className="block truncate font-medium">{scan.label}</span>
                <span className="block truncate text-xs text-muted">
                  {plural(scan.findings_count, "finding")} ·{" "}
                  <Time value={scan.created_at} style="relative" />
                </span>
              </span>
              <ScanPill status={scan.status} />
            </Link>
          ))}
          {overview && overview.activity.length + overview.pending_fixes.length === 0 ? (
            <p className="px-3 py-4 text-muted">Nothing new in the last seven days.</p>
          ) : null}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
