import Link from "next/link";
import { ArrowUpRight } from "lucide-react";

import { SectionHeader } from "@/components/section-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatDate, type ComparisonFinding, type ScanComparison } from "@/lib/api";

const METRICS: { key: keyof ScanComparison["counts"]; label: string; tone: string }[] = [
  { key: "new", label: "New", tone: "text-red-300" },
  { key: "reopened", label: "Reopened", tone: "text-amber-300" },
  { key: "fixed", label: "Fixed", tone: "text-emerald-300" },
  { key: "unchanged", label: "Unchanged", tone: "text-muted-foreground" },
];

function FindingGroup({
  title,
  findings,
  tone,
}: {
  title: string;
  findings: ComparisonFinding[];
  tone: string;
}) {
  if (findings.length === 0) return null;
  return (
    <div>
      <p className="text-[9.5px] font-medium uppercase tracking-label text-muted-foreground">
        {title} ({findings.length})
      </p>
      <ul className="mt-1.5 space-y-1.5">
        {findings.slice(0, 6).map((finding) => (
          <li key={`${finding.path}-${finding.line}-${finding.rule_id}`} className="min-w-0">
            <p className={`truncate text-[11.5px] ${tone}`}>{finding.title}</p>
            <p className="truncate font-mono text-[10px] text-muted-foreground">
              {finding.path}:{finding.line} · {finding.rule_id}
            </p>
          </li>
        ))}
      </ul>
      {findings.length > 6 ? (
        <p className="mt-1 text-[10px] text-muted-foreground">
          …and {findings.length - 6} more
        </p>
      ) : null}
    </div>
  );
}

export function ScanComparisonSection({ comparison }: { comparison: ScanComparison }) {
  return (
    <section aria-labelledby="changes-heading">
      <SectionHeader
        id="changes-heading"
        title="Changes since baseline"
        description={`Compared with the scan from ${formatDate(comparison.base.created_at)}.`}
        action={
          <Link
            href={`/scans/${comparison.base.scan_id}`}
            className="inline-flex items-center gap-1 text-[11px] text-muted-foreground no-underline hover:text-foreground"
          >
            Open baseline
            <ArrowUpRight className="h-3 w-3" aria-hidden />
          </Link>
        }
      />
      <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <div className="grid grid-cols-4 gap-2 sm:col-span-2 xl:col-span-2">
          {METRICS.map((metric) => (
            <div
              key={metric.key}
              className="rounded-lg border border-border bg-surface px-3 py-2.5"
            >
              <p className="text-[9.5px] uppercase tracking-label text-muted-foreground">
                {metric.label}
              </p>
              <p className={`mt-1 font-mono text-[18px] tabular-nums ${metric.tone}`}>
                {comparison.counts[metric.key]}
              </p>
            </div>
          ))}
        </div>
        <Card className="sm:col-span-2 xl:col-span-2">
          <CardHeader>
            <CardTitle className="text-[11px]">What changed</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-3 sm:grid-cols-2">
            <FindingGroup title="New" findings={comparison.new} tone="text-red-300" />
            <FindingGroup title="Reopened" findings={comparison.reopened} tone="text-amber-300" />
            <FindingGroup title="Fixed" findings={comparison.fixed} tone="text-emerald-300" />
            {comparison.counts.new === 0 &&
            comparison.counts.fixed === 0 &&
            comparison.counts.reopened === 0 ? (
              <p className="text-[11px] text-muted-foreground">
                No new, fixed or reopened findings since the baseline.
              </p>
            ) : null}
          </CardContent>
        </Card>
      </div>
    </section>
  );
}
