"use client";

import { useMemo, useState } from "react";
import { ShieldCheck } from "lucide-react";

import { FilterBar } from "@/components/data/filter-bar";
import { EmptyState } from "@/components/ui/empty-state";
import { FindingRow } from "@/components/security/finding-row";
import type { Finding, Severity } from "@/lib/api";

const SEVERITY_OPTIONS = [
  { value: "all", label: "All severities" },
  { value: "critical", label: "Critical" },
  { value: "high", label: "High" },
  { value: "medium", label: "Medium" },
  { value: "low", label: "Low" },
  { value: "info", label: "Info" },
];

export function FindingList({
  findings,
  emptyTitle = "No findings match",
  emptyDescription = "Adjust the filters to see more results.",
}: {
  findings: Finding[];
  emptyTitle?: string;
  emptyDescription?: string;
}) {
  const [query, setQuery] = useState("");
  const [severity, setSeverity] = useState("all");
  const [expandedKey, setExpandedKey] = useState<string | null>(null);

  const filtered = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    return findings.filter((finding) => {
      const matchesSeverity = severity === "all" || finding.severity === (severity as Severity);
      const matchesQuery =
        !normalized ||
        `${finding.title} ${finding.path} ${finding.rule_id} ${finding.cwe ?? ""}`
          .toLowerCase()
          .includes(normalized);
      return matchesSeverity && matchesQuery;
    });
  }, [findings, query, severity]);

  const hasFilters = query.length > 0 || severity !== "all";

  return (
    <div>
      <FilterBar
        searchValue={query}
        onSearchChange={setQuery}
        searchPlaceholder="Filter findings by title, path or rule…"
        filters={[
          {
            id: "severity",
            label: "Severity",
            value: severity,
            options: SEVERITY_OPTIONS,
            onChange: setSeverity,
          },
        ]}
        resultLabel={`${filtered.length} of ${findings.length} findings`}
        onClear={() => {
          setQuery("");
          setSeverity("all");
        }}
        showClear={hasFilters}
      />

      {filtered.length === 0 ? (
        <div className="mt-3 rounded-lg border border-border bg-surface">
          <EmptyState
            compact
            icon={ShieldCheck}
            title={emptyTitle}
            description={emptyDescription}
          />
        </div>
      ) : (
        <ul className="mt-3 overflow-hidden rounded-lg border border-border bg-surface">
          {filtered.map((finding) => {
            const key = `${finding.rule_id}-${finding.path}-${finding.line}-${finding.column}-${finding.fingerprint}`;
            return (
              <FindingRow
                key={key}
                finding={finding}
                panelId={`finding-panel-${key}`}
                expanded={expandedKey === key}
                onToggle={() => setExpandedKey((current) => (current === key ? null : key))}
              />
            );
          })}
        </ul>
      )}
    </div>
  );
}
