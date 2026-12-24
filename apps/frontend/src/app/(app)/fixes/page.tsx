import Link from "next/link";
import { ChevronRight, Wrench } from "lucide-react";

import { Empty, FixPill, PageTitle, SeverityPill, Unavailable } from "@/components/ui/primitives";
import { Time } from "@/components/ui/time";
import { plural, type Fix, type Page } from "@/lib/api";
import { fetchApi } from "@/lib/server";

export const metadata = { title: "Fixes" };

export default async function FixesPage() {
  const result = await fetchApi<Page<Fix>>("/remediations?limit=100");
  if (!result.data) return <Unavailable message={result.error} />;
  const { items, total } = result.data;
  return (
    <>
      <PageTitle
        title="Fixes"
        description={
          total > items.length ? `Newest ${items.length} of ${total}` : plural(total, "suggested fix", "suggested fixes")
        }
      />
      <section className="card px-5 py-2 sm:px-6">
        {items.length === 0 ? (
          <Empty icon={Wrench} title="No fixes yet">
            Open a scan and press Fix on a finding. Securebox suggests a change, or the steps to
            take when no safe automatic change exists.
          </Empty>
        ) : (
          <ul className="divide-y divide-line">
            {items.map((fix) => (
              <li key={fix.id}>
                <Link
                  href={`/fixes/${fix.id}`}
                  className="-mx-2 flex items-center gap-3 rounded-2xl px-2 py-3.5 hover:bg-white"
                >
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-medium">{fix.title}</span>
                    <span className="block truncate text-xs text-muted">
                      {fix.project_name} · {fix.path} ·{" "}
                      <Time value={fix.created_at} style="relative" />
                    </span>
                  </span>
                  <span className="hidden sm:block">
                    <SeverityPill severity={fix.severity} />
                  </span>
                  <FixPill status={fix.status} manual={fix.patch === null} />
                  <ChevronRight className="h-4 w-4 shrink-0 text-muted" aria-hidden />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
