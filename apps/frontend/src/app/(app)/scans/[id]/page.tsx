import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Download, ShieldCheck } from "lucide-react";

import { AutoRefresh } from "@/components/auto-refresh";
import { CancelScan } from "@/components/scans/cancel-scan";
import { Findings } from "@/components/scans/findings";
import { buttonVariants } from "@/components/ui/button";
import {
  CardHeading,
  Empty,
  Notice,
  PageTitle,
  ScanPill,
  SEVERITY_DOT,
  Unavailable,
} from "@/components/ui/primitives";
import { Time } from "@/components/ui/time";
import {
  formatBytes,
  formatDuration,
  isActive,
  plural,
  FINDINGS_PAGE,
  SEVERITIES,
  type ComparisonFinding,
  type FindingRow,
  type Page,
  type Project,
  type ScanComparison,
  type ScanReport,
} from "@/lib/api";
import { fetchApi } from "@/lib/server";

export const metadata: Metadata = { title: "Scan report" };

const REASONS: Record<string, string> = {
  binary: "Not text",
  too_large: "Too large",
  oversized: "Too large",
  unsupported_extension: "File type not checked",
  unsupported: "File type not checked",
  symlink: "Link",
  symlink_directory: "Linked folder",
  unreadable: "Could not be read",
  cancelled: "Scan was stopped",
  not_analyzed_budget: "Time limit reached",
};

function ChangeList({ title, items }: { title: string; items: ComparisonFinding[] }) {
  if (items.length === 0) return null;
  return (
    <details className="mt-3">
      <summary className="cursor-pointer font-medium">
        {title} ({items.length})
      </summary>
      <ul className="mt-2 space-y-2">
        {items.slice(0, 20).map((item, index) => (
          <li key={index} className="min-w-0">
            <p className="truncate">{item.title}</p>
            <p className="truncate font-mono text-xs text-muted">
              {item.path}:{item.line}
            </p>
          </li>
        ))}
      </ul>
    </details>
  );
}

export default async function ScanPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ severity?: string }>;
}) {
  const { id } = await params;
  const asked = (await searchParams).severity ?? "all";
  const severity = ["urgent", "ignored", ...SEVERITIES].includes(asked) ? asked : "all";
  const path = `/scans/${encodeURIComponent(id)}`;
  const result = await fetchApi<ScanReport>(`${path}/summary`);
  if (!result.data) {
    if (result.status === 404) notFound();
    return <Unavailable message={result.error} />;
  }
  const scan = result.data;
  const title = scan.label ?? scan.target_name;

  if (isActive(scan.status)) {
    const share = scan.files_discovered ? (scan.files_scanned / scan.files_discovered) * 100 : 0;
    return (
      <>
        <AutoRefresh active />
        <PageTitle title={title}>
          <CancelScan id={scan.id} />
        </PageTitle>
        <section className="card p-6 sm:p-10" aria-live="polite">
          <ScanPill status={scan.status} />
          <p className="mt-5 text-2xl tracking-tight">
            {scan.files_discovered
              ? `Reading ${scan.files_scanned} of ${plural(scan.files_discovered, "file")}`
              : "Getting ready…"}
          </p>
          <div
            role="progressbar"
            aria-label="Scan progress"
            aria-valuenow={Math.round(share)}
            aria-valuemin={0}
            aria-valuemax={100}
            className="mt-5 h-2.5 overflow-hidden rounded-full bg-fill"
          >
            <div className="h-full rounded-full bg-ink transition-[width]" style={{ width: `${share}%` }} />
          </div>
          <p className="mt-4 text-muted">You can leave this page. The scan keeps running.</p>
        </section>
      </>
    );
  }

  const [findings, comparison, project] = await Promise.all([
    fetchApi<Page<FindingRow>>(`${path}/findings?severity=${severity}&limit=${FINDINGS_PAGE}`),
    fetchApi<ScanComparison>(`${path}/compare`),
    scan.project_id ? fetchApi<Project>(`/projects/${scan.project_id}`) : null,
  ]);
  const changes = comparison.data;
  const fixable = !project || project.data?.last_commit_sha === scan.commit_sha;
  const { coverage } = scan;
  const skipped = Object.entries(coverage.skipped_counts);
  const report = (format: string) => `/api/securebox${path}/report?format=${format}`;
  const link = buttonVariants({ variant: "light", size: "sm" });

  return (
    <>
      <PageTitle
        title={title}
        description={
          <>
            {scan.project_id ? (
              <Link href={`/projects/${scan.project_id}`} className="underline underline-offset-4 hover:text-ink">
                Open project
              </Link>
            ) : (
              scan.target
            )}{" "}
            · Scanned <Time value={scan.created_at} /> · took {formatDuration(scan.duration_ms)}
            {scan.score === null ? "" : ` · Score ${scan.score} of 100`}
          </>
        }
      >
        <a href={report("markdown")} className={link}>
          <Download aria-hidden />
          Report
        </a>
        <a href={report("json")} className={link}>JSON</a>
        <a href={report("sarif")} className={link}>SARIF</a>
      </PageTitle>

      <div className="space-y-3">
        {scan.status === "failed" ? <Notice>{scan.error ?? "This scan failed."}</Notice> : null}
        {scan.status === "cancelled" ? (
          <Notice tone="amber">This scan was stopped. It covers only the files read before that.</Notice>
        ) : null}
        {coverage.truncated && scan.status === "completed" ? (
          <Notice tone="amber">This scan reached a limit, so some files were not checked.</Notice>
        ) : null}
        {!fixable ? (
          <Notice tone="amber">
            The project has newer code than this scan. Open its newest scan to suggest fixes.
          </Notice>
        ) : null}

        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {SEVERITIES.slice(0, 4).map((name) => (
            <div key={name} className="card p-5">
              <dt className="flex items-center gap-2 text-[13px] capitalize text-muted">
                <span
                  aria-hidden
                  className={`h-2 w-2 rounded-full ${SEVERITY_DOT[name]}`}
                />
                {name}
              </dt>
              <dd className="mt-1 text-4xl font-light tracking-tight">
                {(scan.severity_counts[name] ?? 0).toLocaleString("en")}
              </dd>
            </div>
          ))}
        </dl>

        <div className="grid grid-cols-1 items-start gap-3 lg:grid-cols-12">
          <section className="card min-w-0 p-5 sm:p-6 lg:col-span-8">
            <h2 className="mb-4 text-lg font-medium tracking-tight">Findings</h2>
            {!findings.data ? (
              <Notice>{findings.error}</Notice>
            ) : scan.findings_count + scan.dismissed_count === 0 ? (
              <Empty icon={ShieldCheck} title="No findings">
                Nothing matched in the {plural(coverage.files_scanned, "file")} that were read.
              </Empty>
            ) : (
              <Findings
                scanId={scan.id}
                counts={scan.severity_counts}
                ignored={scan.dismissed_count}
                first={findings.data}
                initialFilter={severity}
                fixable={fixable}
              />
            )}
          </section>

          <aside className="min-w-0 space-y-3 lg:col-span-4">
            <section id="changes" className="card scroll-mt-6 p-5 sm:p-6">
              <CardHeading
                title="Since the last scan"
                note={changes?.base.created_at ? <Time value={changes.base.created_at} /> : undefined}
              />
              {changes ? (
                <>
                  <dl className="mt-4 grid grid-cols-3 gap-2 text-center">
                    {[
                      ["New", changes.counts.new + changes.counts.reopened],
                      ["Fixed", changes.counts.fixed],
                      ["Same", changes.counts.unchanged],
                    ].map(([label, value]) => (
                      <div key={label} className="tile min-w-0 px-1 py-3">
                        <dd className={`font-light leading-8 ${Number(value) > 999 ? "text-lg" : "text-2xl"}`}>
                          {value?.toLocaleString("en")}
                        </dd>
                        <dt className="text-xs text-muted">{label}</dt>
                      </div>
                    ))}
                  </dl>
                  <ChangeList title="New" items={[...changes.new, ...changes.reopened]} />
                  <ChangeList title="Fixed" items={changes.fixed} />
                </>
              ) : (
                <p className="mt-3 leading-6 text-muted">
                  {comparison.status === 409
                    ? "There is no earlier finished scan to compare with. Scan again after you make changes."
                    : comparison.error}
                </p>
              )}
            </section>

            <section className="card p-5 sm:p-6">
              <CardHeading
                title="What was read"
                note={`${coverage.files_scanned.toLocaleString("en")} of ${plural(coverage.files_discovered, "file")} · ${formatBytes(coverage.bytes_scanned)}`}
              />
              {skipped.length > 0 ? (
                <>
                  <ul className="mt-4 space-y-1.5">
                    {skipped.map(([reason, count]) => (
                      <li key={reason} className="flex justify-between gap-3">
                        <span className="text-muted">{REASONS[reason] ?? reason.replaceAll("_", " ")}</span>
                        <span>{count}</span>
                      </li>
                    ))}
                  </ul>
                  {coverage.skipped.length > 0 ? (
                    <details className="mt-3">
                      <summary className="cursor-pointer font-medium">Skipped files</summary>
                      <ul className="mt-2 max-h-56 space-y-1 overflow-y-auto font-mono text-xs text-muted">
                        {coverage.skipped.map((entry) => (
                          <li key={entry.path} className="break-all">{entry.path}</li>
                        ))}
                      </ul>
                    </details>
                  ) : null}
                </>
              ) : (
                <p className="mt-3 text-muted">Every file was read.</p>
              )}
              {coverage.ignored_directories.length > 0 ? (
                <p className="mt-3 break-words text-xs leading-5 text-muted">
                  Folders left out: {coverage.ignored_directories.slice(0, 8).join(", ")}
                  {coverage.ignored_directories.length > 8 ? "…" : ""}
                </p>
              ) : null}
              {coverage.notes.map((note) => (
                <p key={note} className="mt-2 text-xs leading-5 text-muted">{note}</p>
              ))}
            </section>
          </aside>
        </div>
      </div>
    </>
  );
}
