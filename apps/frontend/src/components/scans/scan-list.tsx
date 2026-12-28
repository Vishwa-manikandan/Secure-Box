import Link from "next/link";
import { ChevronRight } from "lucide-react";

import { ScanPill, SeveritySummary } from "@/components/ui/primitives";
import { Time } from "@/components/ui/time";
import { plural, type ScanSummary } from "@/lib/api";

/** `named` is false where every scan is of the same project. The time then tells them apart. */
export function ScanList({ scans, named = true }: { scans: ScanSummary[]; named?: boolean }) {
  return (
    <ul className="divide-y divide-line">
      {scans.map((scan) => (
        <li key={scan.id}>
          <Link
            href={`/scans/${scan.id}`}
            className="-mx-2 flex items-center gap-3 rounded-2xl px-2 py-3.5 hover:bg-white"
          >
            <span className="min-w-0 flex-1">
              <span className="block truncate font-medium">{named ? scan.label ?? scan.target_name : <Time value={scan.created_at} />}</span>
              <span className="block truncate text-xs text-muted">
                {named ? (
                  <>
                    <Time value={scan.created_at} /> ·{" "}
                  </>
                ) : null}
                {plural(scan.files_scanned, "file")} read
                {scan.branch ? ` · ${scan.branch}` : ""}
                {!named && scan.branch && scan.commit_sha ? ` · ${scan.commit_sha.slice(0, 7)}` : ""}
              </span>
            </span>
            <span className="hidden md:block">
              {scan.status === "completed" ? <SeveritySummary counts={scan.severity_counts} /> : null}
            </span>
            {scan.status === "completed" ? (
              <span className="text-xs text-muted md:hidden">{scan.findings_count} found</span>
            ) : null}
            {scan.status !== "completed" ? (
              <ScanPill status={scan.status} />
            ) : null}
            <ChevronRight className="h-4 w-4 shrink-0 text-muted" aria-hidden />
          </Link>
        </li>
      ))}
    </ul>
  );
}
