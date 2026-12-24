"use client";

import { useEffect, useMemo, useState } from "react";
import { ChevronDown, ShieldCheck } from "lucide-react";

import { ProposeFixButton } from "@/components/fixes/propose-fix-button";
import { Empty, SeverityPill } from "@/components/ui/primitives";
import { SEVERITIES, type Finding } from "@/lib/api";
import { cn } from "@/lib/utils";

const PAGE = 50;

export function Findings({
  scanId,
  findings,
  initialFilter,
  fixable,
}: {
  scanId: string;
  findings: Finding[];
  initialFilter: string;
  /** False when the stored code has changed since this scan. */
  fixable: boolean;
}) {
  const [filter, setFilter] = useState(initialFilter);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [shown, setShown] = useState(PAGE);

  const ordered = useMemo(
    () =>
      findings
        .map((finding, index) => ({ finding, key: `${finding.fingerprint}-${index}` }))
        .sort(
          (a, b) =>
            SEVERITIES.indexOf(a.finding.severity) - SEVERITIES.indexOf(b.finding.severity),
        ),
    [findings],
  );

  useEffect(() => {
    const fingerprint = window.location.hash.replace(/^#f-/, "");
    const index = ordered.findIndex(({ finding }) => finding.fingerprint === fingerprint);
    const match = ordered[index];
    if (!match) return;
    const timer = window.setTimeout(() => {
      setFilter("all");
      setShown(Math.max(PAGE, index + 1));
      setOpen(match.key);
      window.requestAnimationFrame(() =>
        document.getElementById(`f-${match.key}`)?.scrollIntoView({ block: "center" }),
      );
    });
    return () => window.clearTimeout(timer);
  }, [ordered]);

  const urgent = (finding: Finding) => finding.severity === "critical" || finding.severity === "high";
  const filters = [
    { id: "all", label: "All", count: findings.length },
    { id: "urgent", label: "Urgent", count: findings.filter(urgent).length },
    ...SEVERITIES.map((severity) => ({
      id: severity as string,
      label: severity[0]!.toUpperCase() + severity.slice(1),
      count: findings.filter((finding) => finding.severity === severity).length,
    })),
  ].filter((item) => item.id === "all" || item.id === filter || item.count > 0);

  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const visible = ordered.filter(({ finding }) => {
    if (filter === "urgent" ? !urgent(finding) : filter !== "all" && finding.severity !== filter) {
      return false;
    }
    const text = `${finding.title} ${finding.path} ${finding.rule_id} ${finding.cwe ?? ""}`;
    return words.every((word) => text.toLowerCase().includes(word));
  });

  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Severity">
          {filters.map((item) => (
            <button
              key={item.id}
              type="button"
              aria-pressed={filter === item.id}
              onClick={() => {
                setFilter(item.id);
                setShown(PAGE);
              }}
              className={cn(
                "h-9 rounded-full px-3.5 text-[13px] font-medium",
                filter === item.id ? "bg-ink text-white" : "bg-white shadow-pill hover:bg-fill",
              )}
            >
              {item.label} {item.count}
            </button>
          ))}
        </div>
        <input
          type="search"
          aria-label="Filter findings"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setShown(PAGE);
          }}
          placeholder="Filter by file or rule"
          className="field h-9 rounded-full sm:ml-auto sm:w-56"
        />
      </div>

      {visible.length === 0 ? (
        <Empty icon={ShieldCheck} title="No findings match">
          Change the filter to see the rest.
        </Empty>
      ) : (
        <ul className="mt-3 divide-y divide-line">
          {visible.slice(0, shown).map(({ finding, key }) => {
            const expanded = open === key;
            return (
              <li key={key} id={`f-${key}`}>
                <button
                  type="button"
                  aria-expanded={expanded}
                  onClick={() => setOpen(expanded ? null : key)}
                  className="-mx-2 flex w-[calc(100%+1rem)] items-center gap-3 rounded-2xl px-2 py-3 text-left hover:bg-white"
                >
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-medium">{finding.title}</span>
                    <span className="block truncate font-mono text-xs text-muted">
                      {finding.path}:{finding.line}
                    </span>
                  </span>
                  <SeverityPill severity={finding.severity} />
                  <ChevronDown
                    className={cn("h-4 w-4 shrink-0 text-muted transition-transform", expanded && "rotate-180")}
                    aria-hidden
                  />
                </button>
                {expanded ? (
                  <div className="tile mb-4 mt-1 p-4">
                    <pre className="overflow-x-auto rounded-xl bg-ink px-4 py-3 font-mono text-xs leading-5 text-white">
                      {finding.snippet}
                    </pre>
                    <div className="mt-3 flex flex-col items-start gap-3 sm:flex-row sm:justify-between">
                      <div className="min-w-0">
                        <p className="font-medium">What to do</p>
                        <p className="mt-0.5 max-w-prose leading-6 text-ink-soft">{finding.remediation}</p>
                        <p className="mt-2 text-xs text-muted">
                          {finding.rule_id} · {finding.cwe ?? "No CWE"} · {finding.confidence}% sure
                        </p>
                      </div>
                      {fixable ? (
                        <ProposeFixButton scanId={scanId} fingerprint={finding.fingerprint} />
                      ) : null}
                    </div>
                  </div>
                ) : null}
              </li>
            );
          })}
        </ul>
      )}
      {visible.length > shown ? (
        <button
          type="button"
          onClick={() => setShown(shown + PAGE)}
          className="mt-3 h-11 w-full rounded-full bg-white font-medium shadow-pill hover:bg-fill"
        >
          Show {Math.min(PAGE, visible.length - shown)} more of {visible.length}
        </button>
      ) : null}
    </div>
  );
}
