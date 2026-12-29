"use client";

import Link from "next/link";

import { CardHeading, ScanPill } from "@/components/ui/primitives";
import { Time } from "@/components/ui/time";
import { buttonVariants } from "@/components/ui/button";
import { plural, type Overview } from "@/lib/api";
import { useHydrated } from "@/lib/hydrated";
import { cn } from "@/lib/utils";

const DAYS = 7;

/** Scans of the last seven days as bars, one for each of the reader's local days. */
export function Activity({
  slots,
  latest,
}: {
  slots: Overview["activity_slots"];
  latest: Overview["latest_scan"];
}) {
  const now = useHydrated() ? new Date() : null;

  const days = Array.from({ length: DAYS }, (_, index) => {
    const day = { key: index, label: "\u00a0", name: "", scans: 0, failed: 0 };
    if (!now) return day;
    const back = DAYS - 1 - index;
    const start = new Date(now.getFullYear(), now.getMonth(), now.getDate() - back);
    const end = new Date(now.getFullYear(), now.getMonth(), now.getDate() - back + 1);
    for (const slot of slots) {
      const time = new Date(slot.start);
      if (time < start || time >= end) continue;
      day.scans += slot.scans;
      day.failed += slot.failed;
    }
    day.label = back === 0 ? "Today" : start.toLocaleDateString("en", { weekday: "short" });
    day.name = back === 0 ? "Today" : start.toLocaleDateString("en", { weekday: "long" });
    return day;
  });
  const most = Math.max(1, ...days.map((day) => day.scans));
  const total = days.reduce((sum, day) => sum + day.scans, 0);

  return (
    <section className="card flex flex-1 flex-col p-5 sm:p-6">
      <CardHeading title="Scan activity" note={now ? `Last 7 days · ${plural(total, "scan")}` : "Last 7 days"}>
        <Link href="/scans" className={buttonVariants({ variant: "light", size: "sm" })}>
          Open history
        </Link>
      </CardHeading>
      <div className="relative mb-4 mt-4 flex max-h-[280px] min-h-[176px] flex-1">
        {now && total === 0 ? (
          <p className="absolute inset-x-0 top-1/3 text-center text-[13px] text-muted">
            {latest ? "No scans in the last 7 days" : "Your scans will show here, day by day"}
          </p>
        ) : null}
      <ol className="grid flex-1 grid-cols-7">
        {days.map((day) => (
          <li
            key={day.key}
            tabIndex={day.scans > 0 ? 0 : undefined}
            aria-label={`${day.name}: ${plural(day.scans, "scan")}${day.failed ? `, ${day.failed} failed` : ""}`}
            className="group relative flex min-w-0 flex-col rounded-xl"
          >
            {day.scans > 0 ? (
              <span
                aria-hidden
                className={cn(
                  "pointer-events-none absolute bottom-full z-10 mb-1 hidden whitespace-nowrap rounded-xl bg-ink px-2.5 py-1.5 text-xs text-white group-hover:block group-focus-visible:block",
                  day.key < 2 ? "left-0" : day.key > DAYS - 3 ? "right-0" : "left-1/2 -translate-x-1/2",
                )}
              >
                {day.name}: {plural(day.scans, "scan")}
                {day.failed ? `, ${day.failed} failed` : ""}
              </span>
            ) : null}
            <span aria-hidden className="flex flex-1 flex-col items-center justify-end border-b border-line">
              {day.scans > 0 ? (
                <span className="relative mt-6 w-full flex-1">
                  <span
                    className="absolute inset-x-0 bottom-0 mx-auto w-6 max-w-[70%] rounded-t bg-ink group-hover:bg-ink-soft"
                    style={{ height: `max(4px, ${(day.scans / most) * 100}%)` }}
                  >
                    <span className="absolute bottom-full left-1/2 mb-1 -translate-x-1/2 text-xs font-medium tabular-nums">
                      {day.scans.toLocaleString("en")}
                    </span>
                  </span>
                </span>
              ) : null}
            </span>
            <span aria-hidden className="mt-2 text-center">
              <span
                className={cn(
                  "inline-block text-xs",
                  day.label === "Today"
                    ? "-mx-1 rounded-full bg-[#d9f24c] px-1.5 font-medium"
                    : "text-muted",
                )}
              >
                {day.label}
              </span>
            </span>
          </li>
        ))}
      </ol>
      </div>
      {latest ? (
        <Link
          href={`/scans/${latest.id}`}
          className="tile mt-auto flex items-center gap-3 p-2.5 pr-3 hover:bg-fill"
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
