"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { CardHeading, ScanPill } from "@/components/ui/primitives";
import { Time } from "@/components/ui/time";
import { buttonVariants } from "@/components/ui/button";
import { plural, type Overview } from "@/lib/api";
import { cn } from "@/lib/utils";

const DAYS = 7;

function startOfDay(date: Date): number {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
}

/** Scans of the last seven days, grouped by the reader's local day. */
export function Activity({
  activity,
  latest,
}: {
  activity: Overview["activity"];
  latest: Overview["latest_scan"];
}) {
  const [now, setNow] = useState<Date | null>(null);
  useEffect(() => setNow(new Date()), [activity]);

  const days = Array.from({ length: DAYS }, (_, index) => {
    if (!now) return { key: index, label: "\u00a0", scans: [] as Overview["activity"] };
    const day = new Date(now.getFullYear(), now.getMonth(), now.getDate() - (DAYS - 1 - index));
    return {
      key: index,
      label: index === DAYS - 1 ? "Today" : day.toLocaleDateString("en", { weekday: "short" }),
      scans: activity.filter((scan) => startOfDay(new Date(scan.created_at)) === day.getTime()),
    };
  });

  return (
    <section className="card flex flex-col p-5 sm:p-6">
      <CardHeading title="Scan activity" note={`Last 7 days · ${plural(activity.length, "scan")}`}>
        <Link href="/scans" className={buttonVariants({ variant: "light", size: "sm" })}>
          Open history
        </Link>
      </CardHeading>
      <ol className="relative mt-4 grid flex-1 grid-cols-7 gap-1.5">
        {days.map((day, index) => {
          const failed = day.scans.some((scan) => scan.status === "failed");
          const found = day.scans.some((scan) => scan.findings_count > 0);
          return (
            <li key={day.key} className="relative flex min-w-0 flex-col justify-end">
              {index === DAYS - 1 && now ? (
                <span className="mx-auto mb-1 whitespace-nowrap rounded-full bg-[#d9f24c] px-2 py-0.5 text-[11px] font-medium">
                  {now.toLocaleTimeString("en", { hour: "2-digit", minute: "2-digit", hour12: false })}
                </span>
              ) : null}
              <div className="flex h-11 items-center">
                {day.scans.length > 0 ? (
                  <span
                    className={cn(
                      "block w-full truncate rounded-xl border-l-[3px] px-1.5 py-2 text-center text-xs font-medium sm:px-2",
                      failed
                        ? "border-red-500 bg-red-100 text-red-900"
                        : found
                          ? "border-orange-500 bg-orange-100 text-orange-900"
                          : "border-emerald-500 bg-emerald-100 text-emerald-900",
                    )}
                    title={`${plural(day.scans.length, "scan")}${failed ? ", at least one failed" : found ? ", findings found" : ", all clear"}`}
                  >
                    {day.scans.length}
                    <span className="hidden xl:inline">
                      {" "}
                      {day.scans.length === 1 ? "scan" : "scans"}
                    </span>
                  </span>
                ) : null}
              </div>
              <span className="mt-1 border-t-2 border-dotted border-[#cfd0d5] pt-2 text-center text-xs text-muted">
                {day.label}
              </span>
            </li>
          );
        })}
      </ol>
      {latest ? (
        <Link
          href={`/scans/${latest.id}`}
          className="tile mt-4 flex items-center gap-3 p-2.5 pr-3 hover:bg-fill"
        >
          <span className="grid h-10 min-w-12 place-items-center rounded-[14px] bg-ink px-2 text-sm font-medium text-white">
            {latest.findings_count > 999 ? "999+" : latest.findings_count}
          </span>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-medium">
              Latest: {latest.label ?? latest.target_name}
            </span>
            <span className="block truncate text-xs text-muted">
              {plural(latest.findings_count, "finding")} ·{" "}
              <Time value={latest.created_at} style="relative" />
            </span>
          </span>
          <ScanPill status={latest.status} />
        </Link>
      ) : null}
    </section>
  );
}
