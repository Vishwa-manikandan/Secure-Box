import Link from "next/link";
import { FolderGit2, Package } from "lucide-react";

import { AddProject } from "@/components/projects/add-project";
import { Empty, PageTitle, Pill, SeveritySummary, Unavailable } from "@/components/ui/primitives";
import { Time } from "@/components/ui/time";
import { FINISH_CLASS, finishes } from "@/components/wallet/finish";
import { plural, type AuthOptions, type Overview } from "@/lib/api";
import { fetchApi } from "@/lib/server";
import { cn } from "@/lib/utils";

export const metadata = { title: "Projects" };

export default async function ProjectsPage() {
  const [overview, options] = await Promise.all([
    fetchApi<Overview>("/overview"),
    fetchApi<AuthOptions>("/auth/options"),
  ]);
  if (!overview.data) return <Unavailable message={overview.error} />;
  const { projects } = overview.data;
  const colours = finishes(projects);
  return (
    <>
      <PageTitle title="Projects" description={plural(projects.length, "project")}>
        {options.data ? <AddProject options={options.data} /> : null}
      </PageTitle>
      {projects.length === 0 ? (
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
                <span className={cn("pocket-card", FINISH_CLASS[colours.get(project.id) ?? "cobalt"])}>
                  <span className="truncate">{project.name}</span>
                  {project.source_type === "github" ? (
                    <FolderGit2 className="h-5 w-5 shrink-0" aria-hidden />
                  ) : (
                    <Package className="h-5 w-5 shrink-0" aria-hidden />
                  )}
                </span>
                <span className="pocket-front">
                  <span className="text-[44px] leading-none tracking-[-0.04em]">
                    {project.findings_count ?? "–"}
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
    </>
  );
}
