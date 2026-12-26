import Form from "next/form";
import Link from "next/link";
import { FolderGit2, Package, SearchX } from "lucide-react";

import { AddProject } from "@/components/projects/add-project";
import { buttonVariants } from "@/components/ui/button";
import { Empty, PageTitle, Pill, SeveritySummary, Unavailable } from "@/components/ui/primitives";
import { Pager, pageNumber } from "@/components/ui/pager";
import { Time } from "@/components/ui/time";
import { FINISH_CLASS, finishOf } from "@/components/wallet/finish";
import { plural, type AuthOptions, type OverviewProject, type Page } from "@/lib/api";
import { fetchApi } from "@/lib/server";
import { cn } from "@/lib/utils";

export const metadata = { title: "Projects" };

const SIZE = 24;

export default async function ProjectsPage({
  searchParams,
}: {
  searchParams: Promise<{ page?: string; q?: string | string[] }>;
}) {
  const parameters = await searchParams;
  const page = pageNumber(parameters.page);
  const query = (typeof parameters.q === "string" ? parameters.q : "").trim().slice(0, 200);
  const [result, options] = await Promise.all([
    fetchApi<Page<OverviewProject>>(
      `/overview/projects?limit=${SIZE}&offset=${(page - 1) * SIZE}&q=${encodeURIComponent(query)}`,
    ),
    fetchApi<AuthOptions>("/auth/options"),
  ]);
  if (!result.data) return <Unavailable message={result.error} />;
  const { items: projects, total } = result.data;
  return (
    <>
      <PageTitle title="Projects" description={query ? `${plural(total, "project")} for “${query}”` : plural(total, "project")}>
        {options.data ? <AddProject options={options.data} /> : null}
      </PageTitle>
      {query || total > SIZE ? (
        <Form action="/projects" role="search" className="mb-3 flex gap-2">
          <input
            key={query}
            type="search"
            name="q"
            aria-label="Find a project"
            placeholder="Find a project"
            defaultValue={query}
            maxLength={200}
            className="field h-9 rounded-full sm:w-72"
          />
          <button type="submit" className={buttonVariants({ variant: "light", size: "sm" })}>
            Find
          </button>
          {query ? (
            <Link href="/projects" className={buttonVariants({ variant: "light", size: "sm" })}>
              Clear
            </Link>
          ) : null}
        </Form>
      ) : null}
      {projects.length === 0 && (query || total > 0) ? (
        <section className="card">
          <Empty icon={SearchX} title={query ? "No projects match" : "No more projects"} />
        </section>
      ) : projects.length === 0 ? (
        <section className="card">
          <Empty icon={FolderGit2} title="No projects yet">
            Import a GitHub repository or upload a ZIP. The first scan starts by itself.
          </Empty>
        </section>
      ) : (
        <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {projects.map((project) => (
            <li key={project.id} className="flex">
              <Link href={`/projects/${project.id}`} className="pocket group">
                <span className={cn("pocket-card", FINISH_CLASS[finishOf(project)])}>
                  <span className="truncate">{project.name}</span>
                  {project.source_type === "github" ? (
                    <FolderGit2 className="h-5 w-5 shrink-0" aria-hidden />
                  ) : (
                    <Package className="h-5 w-5 shrink-0" aria-hidden />
                  )}
                </span>
                <span className="pocket-front">
                  <span className="text-[44px] leading-none tracking-[-0.04em]">
                    {project.findings_count?.toLocaleString("en") ?? "–"}
                  </span>
                  <span className="mt-1 text-[13px] text-muted">
                    {project.findings_count === 1 ? "Open finding" : "Open findings"}
                  </span>
                  <span className="mb-3 mt-5 flex justify-between gap-3 text-[13px] text-muted">
                    <span>
                      {project.last_scan_at ? (
                        <>
                          Scanned <Time value={project.last_scan_at} style="relative" />
                        </>
                      ) : (
                        "No finished scan yet"
                      )}
                    </span>
                    {project.score === null ? null : <span>Score {project.score}</span>}
                  </span>
                  {project.score === null ? (
                    <span className="flex">
                      <Pill>Not scanned</Pill>
                    </span>
                  ) : (
                    <SeveritySummary counts={project.severity_counts} />
                  )}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      <Pager page={page} size={SIZE} total={total} path="/projects" query={query} />
    </>
  );
}
