import { ScanLine } from "lucide-react";

import { AutoRefresh } from "@/components/auto-refresh";
import { AddProject } from "@/components/projects/add-project";
import { ScanList } from "@/components/scans/scan-list";
import { Pager, pageNumber } from "@/components/ui/pager";
import { Empty, PageTitle, Unavailable } from "@/components/ui/primitives";
import { isActive, plural, type AuthOptions, type Page, type ScanSummary } from "@/lib/api";
import { fetchApi } from "@/lib/server";

export const metadata = { title: "Scans" };
const SIZE = 25;

export default async function ScansPage({
  searchParams,
}: {
  searchParams: Promise<{ page?: string }>;
}) {
  const page = pageNumber((await searchParams).page);
  const [scans, options] = await Promise.all([
    fetchApi<Page<ScanSummary>>(`/scans?limit=${SIZE}&offset=${(page - 1) * SIZE}`),
    fetchApi<AuthOptions>("/auth/options"),
  ]);
  if (!scans.data) return <Unavailable message={scans.error} />;
  const { items, total } = scans.data;

  return (
    <>
      <AutoRefresh active={items.some((scan) => isActive(scan.status))} />
      <PageTitle title="Scans" description={`${plural(total, "scan")}, newest first`}>
        {options.data ? <AddProject options={options.data} /> : null}
      </PageTitle>
      <section className="card px-5 py-2 sm:px-6">
        {items.length === 0 ? (
          <Empty icon={ScanLine} title={total > 0 ? "No more scans" : "No scans yet"}>
            Add a project and its first scan starts by itself.
          </Empty>
        ) : (
          <ScanList scans={items} />
        )}
      </section>
      <Pager page={page} size={SIZE} total={total} path="/scans" />
    </>
  );
}
