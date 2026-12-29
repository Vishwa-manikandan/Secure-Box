"use client";

import { useState } from "react";
import { SearchX } from "lucide-react";

import { Empty, SeverityPill } from "@/components/ui/primitives";
import type { Rule } from "@/lib/api";
import { cn } from "@/lib/utils";

const CATEGORY: Record<string, string> = {
  secret: "Secrets",
  insecure_code: "Risky code",
  confidential_data: "Personal data",
  dependency: "Outdated packages",
};

export function RuleList({ rules, initialQuery }: { rules: Rule[]; initialQuery: string }) {
  const [query, setQuery] = useState(initialQuery);
  const [category, setCategory] = useState("all");
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const categories = ["all", ...new Set(rules.map((rule) => rule.category))];
  const visible = rules.filter((rule) => {
    const text = `${rule.title} ${rule.id} ${rule.description} ${rule.cwe ?? ""}`.toLowerCase();
    return (
      (category === "all" || rule.category === category) &&
      words.every((word) => text.includes(word))
    );
  });
  return (
    <section className="card p-5 sm:p-6">
      <div className="flex flex-wrap items-center gap-2">
        <div role="group" aria-label="Category" className="flex flex-wrap gap-1.5">
          {categories.map((id) => (
            <button
              key={id}
              type="button"
              aria-pressed={category === id}
              onClick={() => setCategory(id)}
              className={cn(
                "h-9 rounded-full px-3.5 text-[13px] font-medium",
                category === id ? "bg-ink text-white" : "bg-white shadow-pill hover:bg-fill",
              )}
            >
              {id === "all" ? "All" : (CATEGORY[id] ?? id)}
            </button>
          ))}
        </div>
        <input
          type="search"
          aria-label="Filter rules"
          placeholder="Filter rules"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          className="field h-9 rounded-full sm:ml-auto sm:w-64"
        />
      </div>
      {visible.length === 0 ? (
        <Empty icon={SearchX} title="No rules match" />
      ) : (
        <ul className="mt-2 divide-y divide-line">
          {visible.map((rule) => (
            <li key={rule.id} className="flex items-start gap-4 py-4">
              <div className="min-w-0 flex-1 [overflow-wrap:anywhere]">
                <h2 className="font-medium">{rule.title}</h2>
                <p className="mt-0.5 max-w-prose leading-6 text-ink-soft">{rule.description}</p>
                <p className="mt-1 text-xs text-muted">
                  {rule.id}
                  {rule.cwe ? ` · ${rule.cwe}` : ""}
                </p>
              </div>
              <SeverityPill severity={rule.severity} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
