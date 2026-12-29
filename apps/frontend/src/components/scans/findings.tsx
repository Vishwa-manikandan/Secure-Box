"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ChevronDown, ShieldCheck } from "lucide-react";

import { IgnoreFinding, PackageDetails } from "@/components/scans/finding-parts";
import { ProposeFixButton } from "@/components/fixes/propose-fix-button";
import { Empty, Notice, SeverityPill } from "@/components/ui/primitives";
import { FINDINGS_PAGE, SEVERITIES, type FindingRow, type Page, type SeverityCounts } from "@/lib/api";
import { api, messageOf } from "@/lib/client";
import { cn } from "@/lib/utils";

const TYPING_PAUSE_MS = 200;

/** The findings of one scan. The server filters and pages them, since there can be thousands. */
export function Findings({
  scanId,
  counts,
  ignored,
  first,
  initialFilter,
  fixable,
}: {
  scanId: string;
  counts: SeverityCounts;
  /** How many findings of this scan a person has ignored. */
  ignored: number;
  first: Page<FindingRow>;
  initialFilter: string;
  /** False when the stored code has changed since this scan. */
  fixable: boolean;
}) {
  const [filter, setFilter] = useState(initialFilter);
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(first);
  const [open, setOpen] = useState<number | null>(null);
  const [linked, setLinked] = useState<FindingRow | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const router = useRouter();
  const request = useRef(0);
  const timer = useRef(0);

  useEffect(() => {
    const fingerprint = window.location.hash.replace(/^#f-/, "");
    if (!fingerprint || fingerprint === window.location.hash) return;
    let current = true;
    api<Page<FindingRow>>(
      `/scans/${scanId}/findings?limit=1&fingerprint=${encodeURIComponent(fingerprint)}`,
    )
      .then(({ items: [match] }) => {
        if (!current || !match) return;
        setLinked(match);
        setOpen(match.id);
        window.requestAnimationFrame(() =>
          document.getElementById(`f-${match.id}`)?.scrollIntoView({ block: "center" }),
        );
      })
      .catch(() => undefined);
    return () => {
      current = false;
    };
  }, [scanId]);

  useEffect(() => () => window.clearTimeout(timer.current), []);

  async function load(severity: string, text: string, offset: number) {
    // Only the newest request may change the list.
    const id = ++request.current;
    setLoading(true);
    setError(null);
    try {
      const parameters = new URLSearchParams({
        severity,
        q: text.slice(0, 200),
        offset: String(offset),
        limit: String(FINDINGS_PAGE),
      });
      const next = await api<Page<FindingRow>>(`/scans/${scanId}/findings?${parameters}`);
      if (id !== request.current) return;
      setPage((previous) =>
        offset === 0 ? next : { items: [...previous.items, ...next.items], total: next.total },
      );
    } catch (reason) {
      if (id === request.current) setError(messageOf(reason));
    } finally {
      if (id === request.current) setLoading(false);
    }
  }

  function choose(severity: string) {
    window.clearTimeout(timer.current);
    setFilter(severity);
    setLinked(null);
    setMessage(null);
    void load(severity, query, 0);
  }

  /** One choice can cover several findings, so load the list and the counts again. */
  function changed(text: string) {
    setMessage(text);
    setOpen(null);
    setLinked(null);
    void load(filter, query, 0);
    router.refresh();
  }

  function type(text: string) {
    window.clearTimeout(timer.current);
    setQuery(text);
    setLinked(null);
    timer.current = window.setTimeout(() => void load(filter, text, 0), TYPING_PAUSE_MS);
  }

  const count = (name: (typeof SEVERITIES)[number]) => counts[name] ?? 0;
  const filters = [
    { id: "all", label: "All", count: SEVERITIES.reduce((sum, name) => sum + count(name), 0) },
    { id: "urgent", label: "Urgent", count: count("critical") + count("high") },
    ...SEVERITIES.map((severity) => ({
      id: severity as string,
      label: severity[0]!.toUpperCase() + severity.slice(1),
      count: count(severity),
    })),
    { id: "ignored", label: "Ignored", count: ignored },
  ].filter((item) => item.id === "all" || item.id === filter || item.count > 0);

  // A finding opened from a link stays in its place, or comes first when it is further down.
  const elsewhere = linked && !page.items.some((finding) => finding.id === linked.id);
  const rows = elsewhere ? [linked, ...page.items] : page.items;
  const left = page.total - page.items.length;

  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Show">
          {filters.map((item) => (
            <button
              key={item.id}
              type="button"
              aria-pressed={filter === item.id}
              onClick={() => choose(item.id)}
              className={cn(
                "h-9 rounded-full px-3.5 text-[13px] font-medium",
                filter === item.id ? "bg-ink text-white" : "bg-white shadow-pill hover:bg-fill",
              )}
            >
              {item.label} {item.count.toLocaleString("en")}
            </button>
          ))}
        </div>
        <input
          type="search"
          aria-label="Filter findings"
          value={query}
          onChange={(event) => type(event.target.value)}
          placeholder="Filter by file or rule"
          className="field h-9 rounded-full sm:ml-auto sm:w-56"
        />
      </div>

      {error ? (
        <div className="mt-3">
          <Notice>{error}</Notice>
        </div>
      ) : null}
      {message ? (
        <div className="mt-3">
          <Notice tone="green">{message}</Notice>
        </div>
      ) : null}
      {rows.length === 0 ? (
        filter === "all" && !query ? (
          <Empty icon={ShieldCheck} title="No open findings">
            Everything found here is ignored. Choose “Ignored” to see it.
          </Empty>
        ) : (
          <Empty icon={ShieldCheck} title="No findings match">
            Change the filter to see the rest.
          </Empty>
        )
      ) : (
        <ul
          aria-busy={loading}
          className={cn("mt-3 divide-y divide-line transition-opacity", loading && "opacity-60")}
        >
          {rows.map((finding) => {
            const expanded = open === finding.id;
            return (
              <li key={finding.id} id={`f-${finding.id}`}>
                <button
                  type="button"
                  aria-expanded={expanded}
                  onClick={() => setOpen(expanded ? null : finding.id)}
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
                    <p className="mb-3 font-mono text-xs [overflow-wrap:anywhere]">
                      {finding.path}:{finding.line}
                    </p>
                    <pre className="overflow-x-auto rounded-xl bg-ink px-4 py-3 font-mono text-xs leading-5 text-white">
                      {finding.snippet}
                    </pre>
                    <PackageDetails finding={finding} />
                    <div className="mt-3 flex flex-col items-start gap-3 sm:flex-row sm:justify-between">
                      <div className="min-w-0">
                        <p className="font-medium">What to do</p>
                        <p className="mt-0.5 max-w-prose leading-6 text-ink-soft">{finding.remediation}</p>
                        <p className="mt-2 text-xs text-muted">
                          {finding.rule_id} · {finding.cwe ?? "No CWE"} · {finding.confidence}% sure
                        </p>
                      </div>
                      <div className="flex shrink-0 items-start gap-2">
                        <IgnoreFinding scanId={scanId} finding={finding} onChange={changed} />
                        {fixable && !finding.dismissed ? (
                          <ProposeFixButton scanId={scanId} fingerprint={finding.fingerprint} />
                        ) : null}
                      </div>
                    </div>
                  </div>
                ) : null}
              </li>
            );
          })}
        </ul>
      )}
      {left > 0 ? (
        <button
          type="button"
          disabled={loading}
          onClick={() => void load(filter, query, page.items.length)}
          className="mt-3 h-11 w-full rounded-full bg-white font-medium shadow-pill hover:bg-fill disabled:opacity-60"
        >
          Show {Math.min(FINDINGS_PAGE, left)} more of {page.total.toLocaleString("en")}
        </button>
      ) : null}
    </div>
  );
}
