"use client";

import { useMemo, useState } from "react";
import { SearchX } from "lucide-react";

import { FilterBar } from "@/components/data/filter-bar";
import { SeverityIndicator } from "@/components/security/severity-indicator";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import type { Rule, RuleCatalog } from "@/lib/api";

const CATEGORY_LABEL: Record<string, { title: string; description: string }> = {
  secret: {
    title: "Secrets",
    description: "Credentials committed into source, configuration or fixtures.",
  },
  insecure_code: {
    title: "Insecure code",
    description: "Language-level patterns that commonly lead to exploitable behaviour.",
  },
  confidential_data: {
    title: "Confidential data",
    description: "Personal data, embedded credentials and sensitive files in the repository.",
  },
  dependency: {
    title: "Dependencies",
    description: "Manifest versions that fall inside a known advisory range.",
  },
};

export function RuleCatalogView({ catalog }: { catalog: RuleCatalog }) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("all");
  const [severity, setSeverity] = useState("all");

  const categories = useMemo(
    () => Array.from(new Set(catalog.rules.map((rule) => rule.category))).sort(),
    [catalog.rules],
  );

  const filtered = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    return catalog.rules.filter((rule) => {
      const matchesQuery =
        !normalized ||
        `${rule.title} ${rule.id} ${rule.description} ${rule.cwe ?? ""}`
          .toLowerCase()
          .includes(normalized);
      const matchesCategory = category === "all" || rule.category === category;
      const matchesSeverity = severity === "all" || rule.severity === severity;
      return matchesQuery && matchesCategory && matchesSeverity;
    });
  }, [catalog.rules, category, query, severity]);

  const groups = useMemo(() => {
    return categories
      .map((key) => ({
        key,
        rules: filtered.filter((rule) => rule.category === key),
      }))
      .filter((group) => group.rules.length > 0);
  }, [categories, filtered]);

  const hasFilters = query.length > 0 || category !== "all" || severity !== "all";

  return (
    <div className="space-y-5">
      <FilterBar
        searchValue={query}
        onSearchChange={setQuery}
        searchPlaceholder="Filter rules by title, id or CWE…"
        filters={[
          {
            id: "category",
            label: "Category",
            value: category,
            options: [
              { value: "all", label: "All categories" },
              ...categories.map((key) => ({
                value: key,
                label: CATEGORY_LABEL[key]?.title ?? key,
              })),
            ],
            onChange: setCategory,
          },
          {
            id: "severity",
            label: "Severity",
            value: severity,
            options: [
              { value: "all", label: "All severities" },
              { value: "critical", label: "Critical" },
              { value: "high", label: "High" },
              { value: "medium", label: "Medium" },
              { value: "low", label: "Low" },
              { value: "info", label: "Info" },
            ],
            onChange: setSeverity,
          },
        ]}
        resultLabel={`${filtered.length} of ${catalog.total} rules`}
        onClear={() => {
          setQuery("");
          setCategory("all");
          setSeverity("all");
        }}
        showClear={hasFilters}
      />

      {groups.length === 0 ? (
        <div className="rounded-lg border border-border bg-surface">
          <EmptyState
            compact
            icon={SearchX}
            title="No rules match"
            description="Adjust the search or filters to see the rest of the catalog."
          />
        </div>
      ) : (
        groups.map((group) => (
          <section key={group.key} aria-labelledby={`category-${group.key}`}>
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <div>
                <h2
                  id={`category-${group.key}`}
                  className="text-[13px] font-semibold tracking-tight text-foreground"
                >
                  {CATEGORY_LABEL[group.key]?.title ?? group.key}
                </h2>
                <p className="mt-0.5 text-[11px] text-muted-foreground">
                  {CATEGORY_LABEL[group.key]?.description ?? ""}
                </p>
              </div>
              <span className="font-mono text-[10px] tabular-nums text-muted-foreground">
                {group.rules.length}
              </span>
            </div>

            <ul className="mt-2.5 divide-y divide-border/60 overflow-hidden rounded-lg border border-border bg-surface">
              {group.rules.map((rule) => (
                <RuleRow key={rule.id} rule={rule} />
              ))}
            </ul>
          </section>
        ))
      )}
    </div>
  );
}

function RuleRow({ rule }: { rule: Rule }) {
  return (
    <li className="px-3.5 py-3 transition-colors hover:bg-white/[0.015]">
      <div className="flex flex-wrap items-start gap-x-3 gap-y-2">
        <div className="w-[78px] shrink-0">
          <SeverityIndicator severity={rule.severity} />
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-[12.5px] font-medium text-foreground">{rule.title}</h3>
            <code className="font-mono text-[10px] text-muted-foreground">{rule.id}</code>
            {rule.cwe ? <Badge variant="outline">{rule.cwe}</Badge> : null}
          </div>
          <p className="mt-1 text-[11.5px] leading-5 text-muted-foreground">{rule.description}</p>
          <p className="mt-1 text-[11px] leading-5 text-muted-foreground/80">
            <span className="text-foreground/80">Remediation: </span>
            {rule.remediation}
          </p>
          <p className="mt-1.5 font-mono text-[10px] text-muted-foreground/70">
            {rule.fileGlobs.length > 0 ? rule.fileGlobs.join("  ") : "Any file"}
          </p>
        </div>
      </div>
    </li>
  );
}
