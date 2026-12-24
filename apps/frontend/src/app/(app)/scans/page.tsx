import Link from "next/link";
import { ScanLine } from "lucide-react";

import { AutoRefresh } from "@/components/auto-refresh";
import { AddProject } from "@/components/projects/add-project";
import { ScanList } from "@/components/scans/scan-list";
import { buttonVariants } from "@/components/ui/button";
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
  const page = Math.max(1, Number.parseInt((await searchParams).page ?? "1", 10) || 1);
  const [scans, options] = await Promise.all([
    fetchApi<Page<ScanSummary>>(`/scans?limit=${SIZE}&offset=${(page - 1) * SIZE}`),
    fetchApi<AuthOptions>("/auth/options"),
  ]);
  if (!scans.data) return <Unavailable message={scans.error} />;
  const { items, total } = scans.data;
  const pages = Math.max(1, Math.ceil(total / SIZE));
  const link = buttonVariants({ variant: "light", size: "sm" });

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
      {pages > 1 ? (
        <nav aria-label="Pages" className="mt-4 flex items-center justify-center gap-3">
          {page > 1 ? <Link className={link} href={`/scans?page=${page - 1}`}>Newer</Link> : null}
          <span className="text-muted">
            {page} of {pages}
          </span>
          {page < pages ? <Link className={link} href={`/scans?page=${page + 1}`}>Older</Link> : null}
        </nav>
      ) : null}
    </>
  );
}
