import { RuleList } from "@/components/rules/rule-list";
import { PageTitle, Unavailable } from "@/components/ui/primitives";
import type { Rule } from "@/lib/api";
import { fetchApi } from "@/lib/server";

export const metadata = { title: "Rules" };

export default async function RulesPage({
  searchParams,
}: {
  searchParams: Promise<{ q?: string }>;
}) {
  const { q = "" } = await searchParams;
  const result = await fetchApi<{ total: number; rules: Rule[] }>("/rules");
  if (!result.data) return <Unavailable message={result.error} />;
  return (
    <>
      <PageTitle title="Rules" description={`${result.data.total} checks run on every scan`} />
      <RuleList key={q} rules={result.data.rules} initialQuery={q} />
    </>
  );
}
