import Link from "next/link";
import { FolderGit2, Package } from "lucide-react";

import { AddProject } from "@/components/projects/add-project";
import { Empty, PageTitle, Pill, SeveritySummary, Unavailable } from "@/components/ui/primitives";
import { Time } from "@/components/ui/time";
import { plural, type AuthOptions, type Overview } from "@/lib/api";
import { fetchApi } from "@/lib/server";

export const metadata = { title: "Projects" };

export default async function ProjectsPage() {
  const [overview, options] = await Promise.all([
    fetchApi<Overview>("/overview"),
    fetchApi<AuthOptions>("/auth/options"),
  ]);
  if (!overview.data) return <Unavailable message={overview.error} />;
  const { projects } = overview.data;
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
              <Link
                href={`/projects/${project.id}`}
                className="card flex min-h-48 w-full min-w-0 flex-col p-5 hover:bg-white"
              >
                <span className="flex items-center justify-between">
                  <span className="grid h-11 w-11 place-items-center rounded-full bg-ink text-white">
                    {project.source_type === "github" ? (
                      <FolderGit2 className="h-5 w-5" aria-hidden />
                    ) : (
                      <Package className="h-5 w-5" aria-hidden />
                    )}
                  </span>
                  {project.score === null ? (
                    <Pill>Not scanned</Pill>
                  ) : (
                    <span className="text-3xl font-light tracking-tight">
                      {project.score}
                      <span className="text-sm text-muted"> / 100</span>
                    </span>
                  )}
                </span>
                <span className="mt-auto block truncate pt-5 text-lg font-medium">{project.name}</span>
                <span className="mb-3 block text-[13px] text-muted">
                  {project.last_scan_at ? (
                    <>
                      Scanned <Time value={project.last_scan_at} style="relative" />
                    </>
                  ) : (
                    "No finished scan yet"
                  )}
                </span>
                {project.score === null ? null : <SeveritySummary counts={project.severity_counts} />}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
