import Link from "next/link";
import { notFound } from "next/navigation";
import { CheckCircle2 } from "lucide-react";

import { Diff } from "@/components/fixes/diff";
import { FixActions } from "@/components/fixes/fix-actions";
import { buttonVariants } from "@/components/ui/button";
import { FixPill, Notice, PageTitle, SeverityPill, Unavailable } from "@/components/ui/primitives";
import type { Fix } from "@/lib/api";
import { fetchApi } from "@/lib/server";

export const metadata = { title: "Fix" };

export default async function FixPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const result = await fetchApi<Fix>(`/remediations/${encodeURIComponent(id)}`);
  if (!result.data) {
    if (result.status === 404) notFound();
    return <Unavailable message={result.error} />;
  }
  const fix = result.data;
  return (
    <>
      <PageTitle title={fix.title} description={`${fix.project_name} · ${fix.path}`}>
        <Link
          href={`/scans/${fix.scan_id}#f-${fix.fingerprint}`}
          className={buttonVariants({ variant: "light", size: "sm" })}
        >
          Open scan
        </Link>
      </PageTitle>
      <div className="grid grid-cols-1 items-start gap-3 lg:grid-cols-12">
        <section className="card min-w-0 p-5 sm:p-6 lg:col-span-8">
          <div className="mb-4 flex flex-wrap gap-2">
            <FixPill status={fix.status} manual={fix.patch === null} />
            <SeverityPill severity={fix.severity} />
          </div>
          {fix.patch ? (
            <Diff patch={fix.patch} />
          ) : (
            <p className="text-xl leading-snug tracking-tight">
              This one needs a person. Follow the steps below, then scan again.
            </p>
          )}
          {fix.status === "verified" ? (
            <p className="mt-4 flex items-start gap-2 leading-6 text-emerald-900">
              <CheckCircle2 className="mt-1 h-4 w-4 shrink-0" aria-hidden />
              The changed copy was scanned again and this finding is gone.
              {fix.verification.testsRun ? " The tests passed too." : " Your own tests were not run."}{" "}
              Download the patch and apply it with “git apply”.
            </p>
          ) : null}
          {fix.error ? (
            <div className="mt-4">
              <Notice tone="amber">{fix.error}</Notice>
            </div>
          ) : null}
          <div className="mt-5 empty:hidden">
            <FixActions fix={fix} />
          </div>
          {fix.patch && fix.status === "proposed" ? (
            <p className="mt-3 text-[13px] leading-5 text-muted">
              Approving changes only a private copy and checks it. Your repository stays as it is.
            </p>
          ) : null}
        </section>
        <aside className="card p-5 leading-6 sm:p-6 lg:col-span-4">
          <h2 className="font-medium">Why it matters</h2>
          <p className="mt-1 text-ink-soft">{fix.impact}</p>
          <h2 className="mt-5 font-medium">What was found</h2>
          <p className="mt-1 break-words text-ink-soft">{fix.explanation}</p>
          {fix.manual_steps.length > 0 ? (
            <>
              <h2 className="mt-5 font-medium">Steps</h2>
              <ol className="mt-1 list-decimal space-y-2 pl-5 text-ink-soft">
                {fix.manual_steps.map((step) => (
                  <li key={step}>{step}</li>
                ))}
              </ol>
            </>
          ) : null}
        </aside>
      </div>
    </>
  );
}
