import Link from "next/link";

import { ApiUnavailable } from "@/components/api-unavailable";
import { PageHeader } from "@/components/page-header";
import { RuleCatalogView } from "@/components/rules/rule-catalog-view";
import { buttonVariants } from "@/components/ui/button";
import { DataSourceBadge } from "@/components/ui/data-source-badge";
import { fetchApi, type RuleCatalog } from "@/lib/api";

export const dynamic = "force-dynamic";
export const metadata = { title: "Rule catalog" };

export default async function RulesPage() {
  const result = await fetchApi<RuleCatalog>("/rules");

  return (
    <div className="space-y-5">
      <PageHeader
        title="Rule catalog"
        description={
          result.data
            ? `${result.data.total} declarative rules. Every finding carries a stable fingerprint, a CWE reference and a remediation note.`
            : "Declarative detection rules used by the local scanner."
        }
        badge={<DataSourceBadge kind="live" />}
        actions={
          <Link href="/security" className={buttonVariants({ variant: "secondary" })}>
            Security Center
          </Link>
        }
      />

      {result.data ? (
        <RuleCatalogView catalog={result.data} />
      ) : (
        <ApiUnavailable message={result.error} />
      )}
    </div>
  );
}
