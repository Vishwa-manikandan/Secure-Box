import { ApiUnavailable } from "@/components/api-unavailable";
import { PageHeader } from "@/components/page-header";
import { RepositoryManager } from "@/components/repositories/repository-manager";
import { DataSourceBadge } from "@/components/ui/data-source-badge";
import { fetchApi, type ProjectList } from "@/lib/api";

export const dynamic = "force-dynamic";
export const metadata = { title: "Repositories" };

export default async function RepositoriesPage() {
  const result = await fetchApi<ProjectList>("/projects?limit=100");

  return (
    <div className="space-y-5">
      <PageHeader
        title="Repositories"
        description="Import GitHub repositories into a managed local copy, scan them and synchronize them again when the branch changes."
        badge={<DataSourceBadge kind="live" />}
      />

      {result.data ? (
        <RepositoryManager projects={result.data.items} />
      ) : (
        <ApiUnavailable message={result.error} />
      )}
    </div>
  );
}
