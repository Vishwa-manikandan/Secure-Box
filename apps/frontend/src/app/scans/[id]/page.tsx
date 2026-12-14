import Link from "next/link";
import { notFound } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  Download,
  FileWarning,
  ShieldCheck,
} from "lucide-react";

import { ApiUnavailable } from "@/components/api-unavailable";
import { PageHeader } from "@/components/page-header";
import { SectionHeader } from "@/components/section-header";
import { ScanComparisonSection } from "@/components/scans/scan-comparison";
import { FindingList } from "@/components/security/finding-list";
import { ScanProgress } from "@/components/security/scan-progress";
import { SecurityMetric } from "@/components/security/security-metric";
import { StatusBadge } from "@/components/status-badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { DataSourceBadge } from "@/components/ui/data-source-badge";
import {
  fetchApi,
  formatBytes,
  formatDate,
  formatDuration,
  type ScanComparison,
  type ScanDetail,
  type Severity,
} from "@/lib/api";
import { percent } from "@/lib/format";

export const dynamic = "force-dynamic";

type MetricSeverity = Exclude<Severity, "info">;

const SEVERITIES: MetricSeverity[] = ["critical", "high", "medium", "low"];

export default async function ScanDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const [result, comparisonResult] = await Promise.all([
    fetchApi<ScanDetail>(`/scans/${id}`),
    fetchApi<ScanComparison>(`/scans/${id}/compare`),
  ]);

  if (!result.data) {
    if (result.status === 404) {
      notFound();
    }
    return (
      <div className="space-y-4">
        <Link
          href="/scans"
          className="inline-flex items-center gap-1.5 text-[11px] text-muted-foreground no-underline hover:text-foreground"
        >
          <ArrowLeft className="h-3 w-3" aria-hidden />
          Scan history
        </Link>
        <ApiUnavailable message={result.error} />
      </div>
    );
  }

  const scan = result.data;
  const coverage = scan.coverage;

  return (
    <div className="space-y-5">
      <Link
        href="/scans"
        className="inline-flex items-center gap-1.5 text-[11px] text-muted-foreground no-underline transition-colors hover:text-foreground"
      >
        <ArrowLeft className="h-3 w-3" aria-hidden />
        Scan history
      </Link>

      <PageHeader
        title={scan.label ?? scan.target_name}
        badge={
          <div className="flex items-center gap-2">
            <StatusBadge status={scan.status} />
            <DataSourceBadge kind="live" />
          </div>
        }
        description={
          <span className="block">
            <span className="block font-mono text-[11px]">{scan.target}</span>
            <span className="mt-1 block text-[11.5px]">
              {formatDate(scan.created_at)} · {formatDuration(scan.duration_ms)} ·{" "}
              {scan.files_scanned} of {scan.files_discovered} files analyzed
            </span>
          </span>
        }
        actions={
          <>
            <a
              href={`/api/securebox/scans/${scan.id}/report?format=json`}
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              <Download aria-hidden />
              JSON
            </a>
            <a
              href={`/api/securebox/scans/${scan.id}/report?format=markdown`}
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              <Download aria-hidden />
              Markdown
            </a>
            <a
              href={`/api/securebox/scans/${scan.id}/sarif`}
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              <Download aria-hidden />
              SARIF
            </a>
            <Link href="/scans?new=1" className={buttonVariants({ size: "sm" })}>
              New scan
            </Link>
          </>
        }
      />

      <section aria-label="Severity summary" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {SEVERITIES.map((severity) => (
          <SecurityMetric
            key={severity}
            label={severity}
            value={scan.severity_counts[severity] ?? 0}
            hint={
              severity === "critical"
                ? "Revoke before anything else"
                : severity === "high"
                  ? "Fix before shipping"
                  : severity === "medium"
                    ? "Fix in the next pass"
                    : "Track and harden"
            }
            tone={severity}
          />
        ))}
      </section>

      {comparisonResult.data ? (
        <ScanComparisonSection comparison={comparisonResult.data} />
      ) : null}

      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <section aria-labelledby="findings-heading" className="min-w-0">
          <SectionHeader
            id="findings-heading"
            title="Findings"
            description="Snippets are redacted before they leave the scanner."
            action={
              <span className="font-mono text-[10px] tabular-nums text-muted-foreground">
                {scan.findings_count} total
              </span>
            }
          />
          <div className="mt-3">
            {scan.findings.length === 0 ? (
              <Card>
                <div className="flex flex-col items-center px-6 py-12 text-center">
                  <ShieldCheck className="h-5 w-5 text-primary" aria-hidden />
                  <p className="mt-3 text-[13px] font-medium">No findings in the analyzed files</p>
                  <p className="mt-1.5 max-w-sm text-[11.5px] leading-5 text-muted-foreground">
                    A clean result only covers files that were actually read. Check the coverage
                    panel before treating this scan as complete.
                  </p>
                </div>
              </Card>
            ) : (
              <FindingList
                findings={scan.findings}
                emptyTitle="No findings match"
                emptyDescription="Adjust the severity filter or search query."
              />
            )}
          </div>
        </section>

        <aside className="min-w-0 space-y-4">
          <Card>
            <CardHeader>
              <CardTitle id="coverage-heading">Coverage</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <ScanProgress
                label="Files analyzed"
                value={percent(coverage.files_scanned, coverage.files_discovered)}
                detail={`${coverage.files_scanned} of ${coverage.files_discovered} discovered files`}
                tone={coverage.truncated ? "warning" : "success"}
              />

              <dl className="grid grid-cols-2 gap-2">
                {[
                  ["Discovered", coverage.files_discovered],
                  ["Analyzed", coverage.files_scanned],
                  ["Skipped", coverage.files_skipped],
                  ["Bytes read", formatBytes(coverage.bytes_scanned)],
                ].map(([label, value]) => (
                  <div
                    key={String(label)}
                    className="rounded-md border border-border bg-white/[0.015] p-2.5"
                  >
                    <dt className="text-[9.5px] uppercase tracking-label text-muted-foreground">
                      {label}
                    </dt>
                    <dd className="mt-1 font-mono text-[14px] tabular-nums text-foreground">
                      {value}
                    </dd>
                  </div>
                ))}
              </dl>

              {coverage.truncated ? (
                <p className="flex items-start gap-2 rounded-md border border-amber-500/25 bg-amber-500/[0.06] px-2.5 py-2 text-[10.5px] leading-4 text-amber-200">
                  <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" aria-hidden />
                  This scan was truncated. Review the notes before relying on the finding count.
                </p>
              ) : null}

              {Object.keys(coverage.skipped_counts).length > 0 ? (
                <div>
                  <p className="text-[9.5px] font-medium uppercase tracking-label text-muted-foreground">
                    Skipped by reason
                  </p>
                  <ul className="mt-1.5 space-y-1">
                    {Object.entries(coverage.skipped_counts).map(([reason, count]) => (
                      <li key={reason} className="flex items-center justify-between gap-3 text-[11px]">
                        <code className="truncate font-mono text-[10px] text-amber-300/90">
                          {reason}
                        </code>
                        <span className="font-mono text-[10px] tabular-nums text-muted-foreground">
                          {count}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : (
                <p className="text-[10.5px] text-muted-foreground">
                  Every discovered file was analyzed.
                </p>
              )}

              {coverage.skipped.length > 0 ? (
                <details className="text-[11px]">
                  <summary className="cursor-pointer text-[10.5px] text-muted-foreground hover:text-foreground">
                    Show skipped files ({coverage.skipped.length})
                  </summary>
                  <ul className="mt-2 max-h-48 space-y-1 overflow-y-auto font-mono text-[10px] text-muted-foreground">
                    {coverage.skipped.map((entry) => (
                      <li key={`${entry.path}-${entry.reason}`} className="truncate">
                        {entry.path}
                        <span className="text-amber-300/80"> ({entry.reason})</span>
                      </li>
                    ))}
                  </ul>
                </details>
              ) : null}

              {coverage.ignored_directories.length > 0 ? (
                <div>
                  <p className="text-[9.5px] font-medium uppercase tracking-label text-muted-foreground">
                    Ignored directories
                  </p>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {coverage.ignored_directories.map((directory) => (
                      <code
                        key={directory}
                        className="rounded border border-border px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground"
                      >
                        {directory}
                      </code>
                    ))}
                  </div>
                </div>
              ) : null}

              {coverage.notes.length > 0 ? (
                <div className="rounded-md border border-border bg-white/[0.015] p-2.5">
                  <p className="flex items-center gap-1.5 text-[10.5px] font-medium text-foreground">
                    <FileWarning className="h-3 w-3 text-amber-300" aria-hidden />
                    Scan notes
                  </p>
                  <ul className="mt-1 space-y-1 text-[10.5px] leading-4 text-muted-foreground">
                    {coverage.notes.map((note) => (
                      <li key={note}>{note}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </CardContent>
          </Card>

          {scan.status === "failed" ? (
            <Card className="border-destructive/40 bg-destructive/[0.06]">
              <CardContent className="p-3.5 text-[11.5px] leading-5 text-red-300">
                This scan failed. Retry with a smaller target or review the server logs.
              </CardContent>
            </Card>
          ) : null}
        </aside>
      </div>
    </div>
  );
}
