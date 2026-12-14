import Link from "next/link";
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  FileSearch,
  ScanLine,
  ShieldAlert,
  ShieldCheck,
  TriangleAlert,
} from "lucide-react";

import { ApiUnavailable } from "@/components/api-unavailable";
import { ActivityTimeline } from "@/components/data/activity-timeline";
import { DataTable, type DataTableColumn } from "@/components/data/data-table";
import { PageHeader } from "@/components/page-header";
import { ScanDialog } from "@/components/scans/scan-dialog";
import { SectionHeader } from "@/components/section-header";
import { ScanProgress } from "@/components/security/scan-progress";
import { SecurityMetric } from "@/components/security/security-metric";
import { SeverityCounts } from "@/components/security/severity-counts";
import { StatusBadge } from "@/components/status-badge";
import { DataSourceBadge } from "@/components/ui/data-source-badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import {
  fetchApi,
  formatDate,
  type RuleCatalog,
  type ScanHistory,
  type ScanSummary,
} from "@/lib/api";
import { percent } from "@/lib/format";

export const dynamic = "force-dynamic";
export const metadata = { title: "Dashboard" };

export default async function DashboardPage() {
  const [scansResult, rulesResult] = await Promise.all([
    fetchApi<ScanHistory>("/scans?limit=50"),
    fetchApi<RuleCatalog>("/rules"),
  ]);

  const scans = scansResult.data?.items ?? [];
  const recent = scans.slice(0, 6);
  const latest = scans[0];
  const rules = rulesResult.data;
  const ruleCount = rules?.total;

  const findings = scans.reduce((sum, scan) => sum + scan.findings_count, 0);
  const criticalHigh = scans.reduce(
    (sum, scan) => sum + (scan.severity_counts.critical ?? 0) + (scan.severity_counts.high ?? 0),
    0,
  );
  const filesAnalyzed = scans.reduce((sum, scan) => sum + scan.files_scanned, 0);
  const historyHint = `Across ${scans.length} recent scan${scans.length === 1 ? "" : "s"}`;

  const columns: DataTableColumn<ScanSummary>[] = [
    {
      id: "scan",
      header: "Scan",
      cell: (scan) => (
        <Link
          href={`/scans/${scan.id}`}
          className="block max-w-[220px] truncate text-[12.5px] font-medium text-foreground no-underline transition-colors hover:text-primary"
        >
          {scan.label ?? scan.target_name}
        </Link>
      ),
    },
    {
      id: "status",
      header: "Status",
      cell: (scan) => <StatusBadge status={scan.status} />,
    },
    {
      id: "findings",
      header: "Findings",
      align: "right",
      cell: (scan) => <SeverityCounts counts={scan.severity_counts} />,
    },
    {
      id: "started",
      header: "Started",
      align: "right",
      cell: (scan) => (
        <span className="font-mono text-[10px] text-muted-foreground">
          {formatDate(scan.created_at)}
        </span>
      ),
      headerClassName: "hidden md:table-cell",
      className: "hidden md:table-cell",
    },
  ];

  const activity = recent.slice(0, 5).map((scan) => ({
    id: scan.id,
    title: scan.status === "failed" ? "Scan failed" : "Scan completed",
    description: `${scan.label ?? scan.target_name} · ${scan.findings_count} finding${
      scan.findings_count === 1 ? "" : "s"
    }`,
    timestamp: scan.created_at,
    icon: scan.status === "failed" ? TriangleAlert : CheckCircle2,
    tone: scan.status === "failed" ? ("danger" as const) : ("success" as const),
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Dashboard"
        description="The security posture recorded by scans in this local workspace."
        badge={<DataSourceBadge kind="live" />}
        actions={<ScanDialog />}
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <SecurityMetric
          label="Scans stored"
          value={scansResult.data?.total ?? "—"}
          icon={ScanLine}
          hint="Total in this workspace"
        />
        <SecurityMetric
          label="Findings detected"
          value={scansResult.data ? findings : "—"}
          icon={ShieldAlert}
          hint={scansResult.data ? historyHint : "API unavailable"}
          tone={findings > 0 ? "high" : "default"}
        />
        <SecurityMetric
          label="Critical & high"
          value={scansResult.data ? criticalHigh : "—"}
          icon={ShieldAlert}
          hint={scansResult.data ? historyHint : "API unavailable"}
          tone={criticalHigh > 0 ? "critical" : "success"}
        />
        <SecurityMetric
          label="Files analyzed"
          value={scansResult.data ? filesAnalyzed : "—"}
          icon={FileSearch}
          hint={scansResult.data ? historyHint : "API unavailable"}
        />
      </div>

      {!scansResult.data ? <ApiUnavailable message={scansResult.error} /> : null}

      {scansResult.data && scans.length === 0 ? (
        <Card>
          <EmptyState
            icon={ShieldCheck}
            title="No scans recorded yet"
            description="Securebox stores real scan results here — findings, coverage, SARIF exports and rule decisions. Run a scan against a local target to populate the dashboard."
            action={
              <Link href="/scans?new=1" className={buttonVariants()}>
                <ScanLine aria-hidden />
                Run the first scan
              </Link>
            }
          />
        </Card>
      ) : null}

      {scans.length > 0 ? (
        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)]">
          <section aria-labelledby="recent-scans-heading" className="min-w-0">
            <SectionHeader
              title="Recent scans"
              description="Newest first, straight from the scan store."
              action={
                <Link
                  href="/scans"
                  className="inline-flex items-center gap-1 text-[11px] text-muted-foreground no-underline transition-colors hover:text-foreground"
                >
                  View all
                  <ArrowRight className="h-3 w-3" aria-hidden />
                </Link>
              }
              id="recent-scans-heading"
            />
            <div className="mt-3">
              <DataTable
                columns={columns}
                rows={recent}
                getRowKey={(scan) => scan.id}
                caption="Most recent scans"
                footer={`${scans.length} most recent scans loaded`}
              />
            </div>
          </section>

          <div className="min-w-0 space-y-6">
            {latest ? (
              <section aria-labelledby="latest-scan-heading">
                <SectionHeader
                  title="Latest scan"
                  id="latest-scan-heading"
                  action={<StatusBadge status={latest.status} />}
                />
                <Card className="mt-3">
                  <CardContent className="space-y-4 p-4">
                    <div className="min-w-0">
                      <p className="truncate font-mono text-[10px] text-muted-foreground">
                        {latest.target}
                      </p>
                      <p className="mt-1 truncate text-[13px] font-medium text-foreground">
                        {latest.label ?? latest.target_name}
                      </p>
                      <p className="mt-1 text-[10.5px] text-muted-foreground">
                        {formatDate(latest.created_at)}
                      </p>
                    </div>

                    <ScanProgress
                      label="File coverage"
                      value={percent(latest.files_scanned, latest.files_discovered)}
                      detail={`${latest.files_scanned} of ${latest.files_discovered} discovered files analyzed`}
                    />

                    <div className="grid grid-cols-4 gap-2 border-t border-border pt-3">
                      {(["critical", "high", "medium", "low"] as const).map((severity) => (
                        <div key={severity}>
                          <p className="font-mono text-[14px] tabular-nums text-foreground">
                            {latest.severity_counts[severity] ?? 0}
                          </p>
                          <p className="mt-0.5 text-[10px] capitalize text-muted-foreground">
                            {severity}
                          </p>
                        </div>
                      ))}
                    </div>

                    <Link
                      href={`/scans/${latest.id}`}
                      className="inline-flex items-center gap-1 text-[11px] font-medium text-primary no-underline hover:underline"
                    >
                      Open scan report
                      <ArrowRight className="h-3 w-3" aria-hidden />
                    </Link>
                  </CardContent>
                </Card>
              </section>
            ) : null}

            <section aria-labelledby="activity-heading">
              <SectionHeader title="Activity" id="activity-heading" />
              <Card className="mt-3">
                <CardContent className="p-4">
                  <ActivityTimeline items={activity} />
                </CardContent>
              </Card>
            </section>

            <section aria-labelledby="rules-heading">
              <SectionHeader
                title="Rule catalog"
                id="rules-heading"
                action={
                  <Link
                    href="/rules"
                    className="text-[11px] text-muted-foreground no-underline transition-colors hover:text-foreground"
                  >
                    Browse
                  </Link>
                }
              />
              <Card className="mt-3">
                <CardContent className="flex items-start gap-3 p-4">
                  <Activity className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden />
                  <div>
                    <p className="text-[12.5px] text-foreground">
                      {ruleCount !== undefined
                        ? `${ruleCount} deterministic rules loaded`
                        : "Rule catalog unavailable"}
                    </p>
                    <p className="mt-1 text-[11px] leading-5 text-muted-foreground">
                      Rules match secrets and risky patterns locally. No code leaves this machine
                      and nothing is executed.
                    </p>
                  </div>
                </CardContent>
              </Card>
            </section>
          </div>
        </div>
      ) : null}

      {scansResult.data && scans.length > 0 && rulesResult.error ? (
        <p className="text-[11px] text-muted-foreground">
          Rule catalog could not be loaded: {rulesResult.error}
        </p>
      ) : null}
    </div>
  );
}
