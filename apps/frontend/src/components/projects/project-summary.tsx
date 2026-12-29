import Link from "next/link";
import { ArrowRight } from "lucide-react";

import { buttonVariants } from "@/components/ui/button";
import { CardHeading, SeveritySummary } from "@/components/ui/primitives";
import { Time } from "@/components/ui/time";
import { plural, type ScanSummary } from "@/lib/api";
import { cn } from "@/lib/utils";

const SHOWN = 12;

/** Where a project stands: the newest finished scan and how it got there. */
export function ProjectSummary({ scans }: { scans: ScanSummary[] }) {
  const finished = scans.filter((scan) => scan.status === "completed");
  const [latest, previous] = finished;
  if (!latest || latest.score === null) return null;
  const history = finished.slice(0, SHOWN).reverse();
  const most = Math.max(1, ...history.map((scan) => scan.findings_count));
  const change = previous ? latest.findings_count - previous.findings_count : 0;
  return (
    <div className="mb-3 grid grid-cols-1 gap-3 lg:grid-cols-12">
      <section className="card flex flex-col p-5 sm:p-6 lg:col-span-5" aria-label="Newest result">
        <CardHeading title="Now" note={<>Scanned <Time value={latest.created_at} style="relative" /></>} />
        <div className="mt-4 flex flex-wrap items-end gap-x-10 gap-y-4">
          <div>
            <p className="text-[64px] font-light leading-none tracking-[-0.045em]">
              {latest.findings_count.toLocaleString("en")}
            </p>
            <p className="mt-1.5 text-muted">{latest.findings_count === 1 ? "Open finding" : "Open findings"}</p>
          </div>
          <div>
            <p className="text-[32px] font-light leading-none tracking-[-0.03em]">
              {latest.score}
              <span className="text-base text-muted"> / 100</span>
            </p>
            <p className="mt-1.5 text-muted">Security score</p>
          </div>
        </div>
        <div className="mb-5 mt-5">
          <SeveritySummary counts={latest.severity_counts} />
        </div>
        <Link href={`/scans/${latest.id}`} className={cn(buttonVariants({ variant: "dark" }), "mt-auto self-start")}>
          Open report
          <ArrowRight aria-hidden />
        </Link>
      </section>

      <section className="card flex flex-col p-5 sm:p-6 lg:col-span-7" aria-label="Open findings over time">
        <CardHeading
          title="Open findings over time"
          note={
            !previous
              ? "The next scan shows if things got better"
              : change === 0
                ? "Same as the scan before"
                : `${plural(Math.abs(change), "finding")} ${change < 0 ? "fewer" : "more"} than the scan before`
          }
        />
        <ol className="mt-6 flex min-h-40 flex-1 items-stretch gap-2">
          {history.map((scan) => (
            <li key={scan.id} className="flex min-w-0 max-w-20 flex-1">
              <Link
                href={`/scans/${scan.id}`}
                aria-label={`Scan with ${plural(scan.findings_count, "finding")}`}
                className="group flex w-full flex-col justify-end rounded-lg pt-5"
              >
                <span aria-hidden className="relative flex-1 border-b border-line">
                  <span
                    className={cn(
                      "absolute inset-x-0 bottom-0 mx-auto w-7 max-w-[80%] rounded-t",
                      scan.id === latest.id ? "bg-ink" : "bg-[#b4b5bc] group-hover:bg-ink-soft",
                    )}
                    style={{ height: `max(3px, ${(scan.findings_count / most) * 100}%)` }}
                  >
                    <span className="absolute bottom-full left-1/2 mb-1 -translate-x-1/2 text-xs font-medium tabular-nums">
                      {scan.findings_count > 9999 ? "9999+" : scan.findings_count}
                    </span>
                  </span>
                </span>
                <span aria-hidden className="mt-2 truncate text-center text-xs text-muted">
                  <Time value={scan.created_at} style="day" />
                </span>
              </Link>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
