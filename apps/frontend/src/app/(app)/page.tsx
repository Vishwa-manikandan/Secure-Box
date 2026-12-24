import Link from "next/link";
import {
  ArrowRight,
  Check,
  CircleHelp,
  Download,
  FolderGit2,
  GitCompareArrows,
  Package,
  ShieldCheck,
  Sparkles,
  Wrench,
} from "lucide-react";

import { AutoRefresh } from "@/components/auto-refresh";
import { Activity } from "@/components/dashboard/activity";
import { Greeting } from "@/components/dashboard/greeting";
import { ScoreCard } from "@/components/dashboard/score-card";
import { ApproveButton } from "@/components/fixes/fix-actions";
import { ProposeFixButton } from "@/components/fixes/propose-fix-button";
import { AddProject } from "@/components/projects/add-project";
import { Notifications } from "@/components/shell/notifications";
import { Search } from "@/components/shell/search";
import { buttonVariants } from "@/components/ui/button";
import {
  CardHeading,
  Empty,
  FixPill,
  Pill,
  SeverityPill,
  Unavailable,
} from "@/components/ui/primitives";
import { Time } from "@/components/ui/time";
import { isActive, plural, type AuthOptions, type Overview, type User } from "@/lib/api";
import { fetchApi } from "@/lib/server";
import { cn } from "@/lib/utils";

export const metadata = { title: "Dashboard" };

function brief(overview: Overview): string {
  const { critical = 0, high = 0 } = overview.open_findings;
  const latest = overview.latest_scan;
  if (latest && isActive(latest.status)) {
    return `Checking ${latest.label ?? latest.target_name} now. ${plural(latest.files_scanned, "file")} read so far.`;
  }
  if (overview.score === null) {
    return "Add your first project. Securebox reads the code, never runs it, and shows leaked secrets, risky code and outdated packages.";
  }
  const urgent = [
    critical > 0 ? `${critical} critical` : null,
    high > 0 ? `${high} high` : null,
  ].filter(Boolean);
  const first =
    urgent.length > 0
      ? `${urgent.join(" and ")} ${critical + high === 1 ? "finding needs" : "findings need"} you.`
      : overview.open_total > 0
        ? `Nothing urgent. ${plural(overview.open_total, "smaller finding")} can wait.`
        : "All clear. No open findings in your projects.";
  const second =
    overview.pending_fixes_total > 0
      ? ` ${plural(overview.pending_fixes_total, "fix is", "fixes are")} ready for your approval.`
      : "";
  return first + second;
}

const PROJECT_COLORS = ["surface-green", "surface-slate", "surface-orange"];

export default async function DashboardPage() {
  const [overviewResult, user, options] = await Promise.all([
    fetchApi<Overview>("/overview"),
    fetchApi<User>("/auth/me"),
    fetchApi<AuthOptions>("/auth/options"),
  ]);
  if (!overviewResult.data) return <Unavailable message={overviewResult.error} />;
  const overview = overviewResult.data;
  const { score, latest_scan: latest } = overview;
  const urgent = (overview.open_findings.critical ?? 0) + (overview.open_findings.high ?? 0);
  const fix = overview.pending_fixes[0];
  const firstName = (user.data?.display_name ?? "there").split(" ")[0] ?? "there";
  const change = overview.score_change;
  const chip = buttonVariants({ variant: "light", size: "sm" });

  return (
    <>
      <AutoRefresh scans={latest && isActive(latest.status) ? [latest.id] : []} />
      <header className="mb-5 flex items-center justify-between gap-4">
        <Greeting name={firstName} />
        <div className="flex shrink-0 items-center gap-2">
          <Search />
          <Notifications attention={overview.pending_fixes_total > 0 || latest?.status === "failed"} />
        </div>
      </header>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
        <section className="card flex flex-col p-5 sm:p-6 lg:col-span-8" aria-label="Security brief">
          <div className="flex items-center gap-3">
            <span className="surface-orange grid h-11 w-11 shrink-0 place-items-center rounded-full text-white">
              <Sparkles className="h-5 w-5" fill="currentColor" aria-hidden />
            </span>
            <div className="min-w-0 flex-1">
              <h2 className="font-medium">Security brief</h2>
              <p className="truncate text-[13px] text-muted">
                {latest ? (
                  <>
                    Last scan <Time value={latest.created_at} style="relative" />
                  </>
                ) : (
                  "No scans yet"
                )}
              </p>
            </div>
            {options.data ? <AddProject options={options.data} variant="light" size="sm" /> : null}
          </div>
          <p className="my-6 flex-1 text-[22px] font-normal leading-snug tracking-[-0.015em] sm:text-2xl">
            {brief(overview)}
          </p>
          <div className="flex flex-wrap items-center gap-2">
            {latest?.status === "completed" ? (
              <>
                <Link href={`/scans/${latest.id}?severity=urgent`} className={chip}>
                  <CircleHelp aria-hidden />
                  What is urgent?
                </Link>
                <Link href={`/scans/${latest.id}#changes`} className={chip}>
                  <GitCompareArrows aria-hidden />
                  What changed?
                </Link>
                <a
                  href={`/api/securebox/scans/${latest.id}/report?format=markdown`}
                  className={chip}
                >
                  <Download aria-hidden />
                  Download report
                </a>
                <Link
                  href={`/scans/${latest.id}`}
                  className="ml-auto inline-flex h-9 items-center gap-2 text-[13px] font-medium hover:underline"
                >
                  Read full report
                  <ArrowRight className="h-4 w-4" aria-hidden />
                </Link>
              </>
            ) : (
              <Link href="/rules" className={chip}>
                <ShieldCheck aria-hidden />
                See what is checked
              </Link>
            )}
          </div>
        </section>

        <section className="card flex flex-col p-5 sm:p-6 lg:col-span-4">
          <div className="flex items-center gap-2.5">
            <h2 className="text-lg font-medium tracking-tight">Needs your approval</h2>
            {overview.pending_fixes_total > 0 ? (
              <span className="grid h-6 min-w-6 place-items-center rounded-lg bg-violet-100 px-1.5 text-xs font-medium text-violet-900">
                {overview.pending_fixes_total}
              </span>
            ) : null}
            <Link href="/fixes" className="ml-auto text-[13px] text-muted hover:text-ink">
              View all
            </Link>
          </div>
          {fix ? (
            <>
              <div className="tile mt-4 p-3.5">
                <div className="flex items-center gap-3">
                  <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-amber-400">
                    <Wrench className="h-[18px] w-[18px]" aria-hidden />
                  </span>
                  <div className="min-w-0">
                    <p className="truncate font-medium">{fix.title}</p>
                    <p className="truncate text-xs text-muted">{fix.project_name}</p>
                  </div>
                </div>
                <p className="mt-3 truncate rounded-xl bg-fill px-3 py-2 font-mono text-xs text-ink-soft">
                  {fix.path}
                </p>
                <div className="mt-3 grid grid-cols-2 gap-2">
                  <ApproveButton id={fix.id} />
                  <Link href={`/fixes/${fix.id}`} className={buttonVariants({ variant: "soft" })}>
                    Review
                  </Link>
                </div>
              </div>
              {overview.pending_fixes[1] ? (
                <p className="mt-3 truncate text-[13px] text-muted">
                  +{overview.pending_fixes_total - 1} more · {overview.pending_fixes[1].title}
                </p>
              ) : null}
            </>
          ) : (
            <div className="flex flex-1 flex-col items-center justify-center py-6 text-center">
              <Check className="h-6 w-6 text-emerald-700" aria-hidden />
              <p className="mt-2 font-medium">Nothing to approve</p>
              <p className="mt-1 max-w-60 text-[13px] leading-5 text-muted">
                Suggested code fixes wait here until you say yes.
              </p>
            </div>
          )}
        </section>

        <div className="grid grid-cols-2 gap-3 lg:col-span-6">
          <ScoreCard
            title="Security score"
            value={score}
            surface={score === null ? "slate" : score >= 70 ? "green" : "orange"}
            status={
              score === null
                ? "No data"
                : score >= 85
                  ? "Strong"
                  : score >= 70
                    ? "On track"
                    : score >= 40
                      ? "Needs work"
                      : "At risk"
            }
            note={
              score === null
                ? "scan a project"
                : change === null || change === 0
                  ? "out of 100"
                  : `${change > 0 ? "+" : "−"}${Math.abs(change)} this week`
            }
            gauge={score}
            href="/projects"
            linkLabel="See the score of each project"
          />
          <ScoreCard
            title="Urgent findings"
            value={score === null ? null : urgent}
            surface={score === null ? "slate" : urgent > 0 ? "orange" : "green"}
            status={score === null ? "No data" : urgent > 0 ? "Act now" : "Clear"}
            note={score === null ? "scan a project" : `of ${overview.open_total} open`}
            gauge={overview.open_total > 0 ? (urgent / overview.open_total) * 100 : null}
            href={latest ? `/scans/${latest.id}` : "/scans"}
            linkLabel="Open the latest scan"
          />
        </div>
        <div className="grid grid-cols-1 lg:col-span-6">
          <Activity activity={overview.activity} latest={latest} />
        </div>

        <section className="card p-5 sm:p-6 lg:col-span-7">
          <CardHeading title="Top priorities" note="Most severe open findings first">
            <Link href="/scans" className={buttonVariants({ variant: "light", size: "sm" })}>
              See all
            </Link>
          </CardHeading>
          {overview.priorities.length === 0 ? (
            <Empty icon={ShieldCheck} title={score === null ? "No findings yet" : "All clear"}>
              {score === null
                ? "The most important findings of your scans appear here."
                : "Your latest scans have no open findings."}
            </Empty>
          ) : (
            <ul className="mt-3 divide-y divide-line">
              {overview.priorities.map((item) => {
                const verified = item.fix_status === "verified";
                return (
                  <li
                    key={`${item.scan_id}-${item.fingerprint}-${item.line}`}
                    className="flex items-center gap-3 py-3"
                  >
                    <span
                      aria-hidden
                      className={cn(
                        "grid h-6 w-6 shrink-0 place-items-center rounded-full border-2",
                        verified ? "border-ink bg-ink text-white" : "border-[#cfd0d5]",
                      )}
                    >
                      {verified ? <Check className="h-3.5 w-3.5" /> : null}
                    </span>
                    <div className="min-w-0 flex-1">
                      <Link
                        href={`/scans/${item.scan_id}#f-${item.fingerprint}`}
                        className="block truncate font-medium hover:underline"
                      >
                        {item.title}
                      </Link>
                      <p className="truncate text-xs text-muted">
                        {item.project_name} · {item.path}:{item.line}
                      </p>
                    </div>
                    <span className="hidden sm:block">
                      {item.fix_status && item.fix_status !== "proposed" ? (
                        <FixPill status={item.fix_status} />
                      ) : (
                        <SeverityPill severity={item.severity} />
                      )}
                    </span>
                    {item.fix_id ? (
                      <Link
                        href={`/fixes/${item.fix_id}`}
                        className={buttonVariants({ variant: "soft", size: "sm" })}
                      >
                        Open
                      </Link>
                    ) : (
                      <ProposeFixButton scanId={item.scan_id} fingerprint={item.fingerprint} />
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <section className="card flex flex-col p-5 sm:p-6 lg:col-span-5">
          <CardHeading title="Projects" note={plural(overview.projects_total, "project")}>
            <Link href="/projects" className={buttonVariants({ variant: "light", size: "sm" })}>
              See all
            </Link>
          </CardHeading>
          {overview.projects.length === 0 ? (
            <Empty icon={FolderGit2} title="No projects yet">
              Import a GitHub repository or upload a ZIP to begin.
            </Empty>
          ) : (
            <ul className="mt-4 grid flex-1 grid-cols-2 gap-3 sm:grid-cols-3">
              {overview.projects.slice(0, 3).map((project, index) => (
                <li key={project.id} className={cn("flex", index === 2 && "hidden sm:flex")}>
                  <Link
                    href={`/projects/${project.id}`}
                    className="tile flex min-h-44 w-full min-w-0 flex-col p-3.5 hover:bg-fill"
                  >
                    <span className="flex items-center justify-between gap-1">
                      <span
                        className={cn(
                          "grid h-9 w-9 shrink-0 place-items-center rounded-full text-white",
                          PROJECT_COLORS[index % PROJECT_COLORS.length],
                        )}
                      >
                        {project.source_type === "github" ? (
                          <FolderGit2 className="h-4 w-4" aria-hidden />
                        ) : (
                          <Package className="h-4 w-4" aria-hidden />
                        )}
                      </span>
                      {project.score === null ? (
                        <Pill>New</Pill>
                      ) : (
                        <Pill tone={project.score >= 70 ? "green" : project.score >= 40 ? "amber" : "red"}>
                          {project.score}
                          <span className="sr-only"> security score</span>
                        </Pill>
                      )}
                    </span>
                    <span className="mt-auto block truncate font-medium">{project.name}</span>
                    <span className="block truncate text-xs text-muted">
                      {project.findings_count === null
                        ? "Not scanned yet"
                        : plural(project.findings_count, "open finding")}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </>
  );
}
