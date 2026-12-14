import Link from "next/link";
import { ArrowRight, ShieldCheck } from "lucide-react";

import { ApiUnavailable } from "@/components/api-unavailable";
import { PageHeader } from "@/components/page-header";
import { SectionHeader } from "@/components/section-header";
import { FindingList } from "@/components/security/finding-list";
import { ScanProgress } from "@/components/security/scan-progress";
import { SecurityMetric } from "@/components/security/security-metric";
import { SeverityCounts } from "@/components/security/severity-counts";
import { StatusBadge } from "@/components/status-badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { DataSourceBadge } from "@/components/ui/data-source-badge";
import { EmptyState } from "@/components/ui/empty-state";
import {
  fetchApi,
  formatDate,
  type RuleCatalog,
  type ScanDetail,
  type ScanHistory,
} from "@/lib/api";
import { percent } from "@/lib/format";

export const dynamic = "force-dynamic";
export const metadata = { title: "Security Center" };

export default async function SecurityPage() {
  const [scansResult, rulesResult] = await Promise.all([
    fetchApi<ScanHistory>("/scans?limit=10"),
    fetchApi<RuleCatalog>("/rules"),
  ]);

  const latest = scansResult.data?.items[0];
  const detailResult = latest
    ? await fetchApi<ScanDetail>(`/scans/${latest.id}`)
    : null;

  const rules = rulesResult.data;
  const categoryCounts = rules
    ? Object.entries(
        rules.rules.reduce<Record<string, number>>((accumulator, rule) => {
          accumulator[rule.category] = (accumulator[rule.category] ?? 0) + 1;
          return accumulator;
        }, {}),
      ).sort((a, b) => b[1] - a[1])
    : [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Security Center"
        description="Findings from the latest stored scan, with rule coverage and remediation guidance."
        badge={<DataSourceBadge kind="live" />}
        actions={
          <Link href="/scans" className={buttonVariants({ variant: "secondary" })}>
            Scan history
          </Link>
        }
      />

      {!scansResult.data ? <ApiUnavailable message={scansResult.error} /> : null}

      {scansResult.data && !latest ? (
        <Card>
          <EmptyState
            icon={ShieldCheck}
            title="No security data yet"
            description="Security Center reads the newest scan in the local database. Run a scan to populate findings, severity counts and coverage."
            action={
              <Link href="/scans?new=1" className={buttonVariants()}>
                Run a scan
              </Link>
            }
          />
        </Card>
      ) : null}

      {latest ? (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {(["critical", "high", "medium", "low"] as const).map((severity) => (
              <SecurityMetric
                key={severity}
                label={severity}
                value={latest.severity_counts[severity] ?? 0}
                hint={`In ${latest.label ?? latest.target_name}`}
                tone={severity}
              />
            ))}
          </div>

          <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)]">
            <section aria-labelledby="findings-heading" className="min-w-0">
              <SectionHeader
                id="findings-heading"
                title="Findings"
                description={`Latest scan · ${formatDate(latest.created_at)}`}
                action={<SeverityCounts counts={latest.severity_counts} />}
              />
              <div className="mt-3">
                {detailResult?.data ? (
                  <FindingList
                    findings={detailResult.data.findings}
                    emptyTitle={
                      detailResult.data.findings.length === 0
                        ? "No findings in the latest scan"
                        : "No findings match"
                    }
                    emptyDescription={
                      detailResult.data.findings.length === 0
                        ? "The latest scan completed without matching any rule. Review the coverage report to confirm the scanned scope."
                        : "Adjust the severity filter or search query."
                    }
                  />
                ) : (
                  <ApiUnavailable
                    message={
                      detailResult?.error ?? "The latest scan report could not be loaded."
                    }
                  />
                )}
              </div>
            </section>

            <aside className="min-w-0 space-y-6">
              <section aria-labelledby="latest-scan-heading">
                <SectionHeader
                  id="latest-scan-heading"
                  title="Latest scan"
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
                      detail={`${latest.files_scanned} of ${latest.files_discovered} files analyzed · ${latest.findings_count} findings`}
                    />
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

              <section aria-labelledby="rule-coverage-heading">
                <SectionHeader
                  id="rule-coverage-heading"
                  title="Rule coverage"
                  action={
                    <Link
                      href="/rules"
                      className="text-[11px] text-muted-foreground no-underline transition-colors hover:text-foreground"
                    >
                      Browse rules
                    </Link>
                  }
                />
                <Card className="mt-3">
                  <CardContent className="p-4">
                    {rules ? (
                      <>
                        <p className="font-mono text-[22px] leading-none text-foreground">
                          {rules.total}
                        </p>
                        <p className="mt-1.5 text-[10.5px] text-muted-foreground">
                          Deterministic rules loaded from the local catalog
                        </p>
                        <ul className="mt-3 space-y-1.5 border-t border-border pt-3">
                          {categoryCounts.slice(0, 5).map(([category, count]) => (
                            <li
                              key={category}
                              className="flex items-center justify-between gap-3 text-[11px]"
                            >
                              <span className="truncate text-muted-foreground">{category}</span>
                              <span className="font-mono text-[10px] tabular-nums text-muted-foreground">
                                {count}
                              </span>
                            </li>
                          ))}
                        </ul>
                      </>
                    ) : (
                      <p className="text-[11px] text-muted-foreground">
                        Rule catalog unavailable: {rulesResult.error}
                      </p>
                    )}
                  </CardContent>
                </Card>
              </section>
            </aside>
          </div>
        </>
      ) : null}
    </div>
  );
}
