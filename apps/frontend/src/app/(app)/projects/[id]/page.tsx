import { notFound } from "next/navigation";
import { ScanLine } from "lucide-react";

import { AutoRefresh } from "@/components/auto-refresh";
import { ProjectActions } from "@/components/projects/project-actions";
import { ProjectSummary } from "@/components/projects/project-summary";
import { ScanList } from "@/components/scans/scan-list";
import { CardHeading, Empty, Notice, PageTitle, Unavailable } from "@/components/ui/primitives";
import { Pager, pageNumber } from "@/components/ui/pager";
import { Time } from "@/components/ui/time";
import { isActive, plural, type Page, type Project, type ScanSummary } from "@/lib/api";
import { fetchApi } from "@/lib/server";

export const metadata = { title: "Project" };

const SIZE = 25;

export default async function ProjectPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ page?: string }>;
}) {
  const page = pageNumber((await searchParams).page);
  const { id } = await params;
  if (!/^\d{1,9}$/.test(id)) notFound();
  const [result, scans] = await Promise.all([
    fetchApi<Project>(`/projects/${id}`),
    fetchApi<Page<ScanSummary>>(`/scans?project_id=${id}&limit=${SIZE}&offset=${(page - 1) * SIZE}`),
  ]);
  if (!result.data) {
    if (result.status === 404) notFound();
    return <Unavailable message={result.error} />;
  }
  const project = result.data;
  const github = project.source_type === "github";
  return (
    <>
      <AutoRefresh active={scans.data?.items.some((scan) => isActive(scan.status)) ?? false} />
      <PageTitle
        title={project.name}
        description={
          <>
            {github ? (
              <a
                href={`https://github.com/${project.repository_name}`}
                target="_blank"
                rel="noreferrer"
                className="underline underline-offset-4 hover:text-ink"
              >
                {project.repository_name}
              </a>
            ) : (
              "Uploaded ZIP"
            )}
            {github && project.last_commit_sha ? ` · ${project.last_commit_sha.slice(0, 7)}` : ""}
            {project.last_synced_at ? (
              <>
                {" "}
                · updated <Time value={project.last_synced_at} style="relative" />
              </>
            ) : null}
          </>
        }
      >
        <ProjectActions project={project} />
      </PageTitle>
      {project.last_sync_error ? (
        <div className="mb-3">
          <Notice>The last update failed: {project.last_sync_error}</Notice>
        </div>
      ) : null}
      {page === 1 && scans.data ? <ProjectSummary scans={scans.data.items} /> : null}
      <section className="card p-5 sm:p-6">
        <CardHeading title="Scans" note={plural(scans.data?.total ?? 0, "scan")} />
        {!scans.data ? (
          <Notice>{scans.error}</Notice>
        ) : scans.data.items.length === 0 ? (
          <Empty icon={ScanLine} title={scans.data.total > 0 ? "No more scans" : "No scans yet"} />
        ) : (
          <div className="mt-2">
            <ScanList scans={scans.data.items} named={false} />
          </div>
        )}
      </section>
      <Pager page={page} size={SIZE} total={scans.data?.total ?? 0} path={`/projects/${id}`} />
    </>
  );
}
