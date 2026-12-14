"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  FileSearch,
  History,
  ScanLine,
  Search,
  type LucideIcon,
} from "lucide-react";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { Kbd } from "@/components/ui/kbd";
import { ALL_NAV_ITEMS } from "@/lib/navigation";
import type { ScanSummary } from "@/lib/api";
import { cn } from "@/lib/utils";

type ResultGroup = "Pages" | "Actions" | "Recent scans";

interface SearchResult {
  id: string;
  label: string;
  hint: string;
  group: ResultGroup;
  href: string;
  icon: LucideIcon;
}

const PAGE_RESULTS: SearchResult[] = ALL_NAV_ITEMS.map((item) => ({
  id: `page-${item.href}`,
  label: item.label,
  hint: item.description,
  group: "Pages",
  href: item.href,
  icon: item.icon,
}));

const ACTION_RESULTS: SearchResult[] = [
  {
    id: "action-new-scan",
    label: "Start a new scan",
    hint: "Run the static scanner over a path inside the configured roots",
    group: "Actions",
    href: "/scans?new=1",
    icon: ScanLine,
  },
  {
    id: "action-rules",
    label: "Browse detection rules",
    hint: "Secret and insecure-code rules used by the scanner",
    group: "Actions",
    href: "/rules",
    icon: FileSearch,
  },
];

export function GlobalSearch({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const [recentScans, setRecentScans] = useState<ScanSummary[]>([]);

  useEffect(() => {
    if (!open) return;
    setQuery("");
    setActiveIndex(0);

    let cancelled = false;
    fetch("/api/securebox/scans?limit=5", { cache: "no-store" })
      .then((response) => (response.ok ? response.json() : null))
      .then((payload: { items?: ScanSummary[] } | null) => {
        if (!cancelled) {
          setRecentScans(Array.isArray(payload?.items) ? payload.items : []);
        }
      })
      .catch(() => {
        if (!cancelled) setRecentScans([]);
      });

    return () => {
      cancelled = true;
    };
  }, [open]);

  const groups = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    const matches = (result: SearchResult) =>
      !normalized || `${result.label} ${result.hint}`.toLowerCase().includes(normalized);

    const scanResults: SearchResult[] = recentScans.map((scan) => ({
      id: `scan-${scan.id}`,
      label: scan.label ?? scan.target_name,
      hint: `${scan.target} · ${scan.findings_count} finding${scan.findings_count === 1 ? "" : "s"}`,
      group: "Recent scans",
      href: `/scans/${scan.id}`,
      icon: History,
    }));

    return (
      [
        { label: "Pages" as const, items: PAGE_RESULTS.filter(matches) },
        { label: "Actions" as const, items: ACTION_RESULTS.filter(matches) },
        { label: "Recent scans" as const, items: scanResults.filter(matches) },
      ] satisfies { label: ResultGroup; items: SearchResult[] }[]
    ).filter((group) => group.items.length > 0);
  }, [query, recentScans]);

  const flatResults = useMemo(() => groups.flatMap((group) => group.items), [groups]);

  useEffect(() => {
    setActiveIndex((index) => Math.min(index, Math.max(flatResults.length - 1, 0)));
  }, [flatResults.length]);

  useEffect(() => {
    if (!open) return;
    document.getElementById(`search-result-${activeIndex}`)?.scrollIntoView({
      block: "nearest",
    });
  }, [activeIndex, open]);

  function activate(result: SearchResult) {
    onOpenChange(false);
    router.push(result.href);
  }

  function handleKeyDown(event: React.KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActiveIndex((index) => Math.min(index + 1, flatResults.length - 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActiveIndex((index) => Math.max(index - 1, 0));
    } else if (event.key === "Enter") {
      event.preventDefault();
      const target = flatResults[activeIndex];
      if (target) activate(target);
    } else if (event.key === "Home") {
      event.preventDefault();
      setActiveIndex(0);
    } else if (event.key === "End") {
      event.preventDefault();
      setActiveIndex(Math.max(flatResults.length - 1, 0));
    }
  }

  let optionIndex = -1;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent hideClose className="max-w-xl gap-0 overflow-hidden p-0">
        <DialogTitle className="sr-only">Search Securebox</DialogTitle>
        <DialogDescription className="sr-only">
          Search pages, actions and recent scans. Use the arrow keys to navigate and Enter to
          open a result.
        </DialogDescription>

        <div className="flex items-center gap-2.5 border-b border-border px-4 py-3">
          <Search className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden />
          <input
            ref={inputRef}
            autoFocus
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setActiveIndex(0);
            }}
            onKeyDown={handleKeyDown}
            placeholder="Search pages, actions and scans…"
            aria-label="Search"
            role="combobox"
            aria-expanded="true"
            aria-controls="securebox-search-results"
            aria-autocomplete="list"
            aria-activedescendant={
              flatResults[activeIndex] ? `search-result-${activeIndex}` : undefined
            }
            className="h-6 w-full bg-transparent text-[13px] text-foreground outline-none placeholder:text-muted-foreground/60"
          />
          <Kbd>Esc</Kbd>
        </div>

        <div
          id="securebox-search-results"
          role="listbox"
          aria-label="Search results"
          className="max-h-[min(58vh,420px)] overflow-y-auto p-1.5"
        >
          {groups.length === 0 ? (
            <div className="px-4 py-10 text-center">
              <p className="text-[12.5px] font-medium text-foreground">No matches</p>
              <p className="mt-1 text-[11px] text-muted-foreground">
                Try a page name, “scan”, or “rules”.
              </p>
            </div>
          ) : (
            groups.map((group) => (
              <div key={group.label} className="mb-1.5 last:mb-0">
                <p
                  role="presentation"
                  className="px-2 pb-1 pt-1.5 text-[10px] font-medium uppercase tracking-label text-muted-foreground/70"
                >
                  {group.label}
                </p>
                {group.items.map((result) => {
                  optionIndex += 1;
                  const index = optionIndex;
                  const active = index === activeIndex;
                  return (
                    <button
                      key={result.id}
                      id={`search-result-${index}`}
                      type="button"
                      role="option"
                      aria-selected={active}
                      onMouseEnter={() => setActiveIndex(index)}
                      onClick={() => activate(result)}
                      className={cn(
                        "flex w-full items-center gap-2.5 rounded-md px-2 py-2 text-left transition-colors",
                        active ? "bg-white/[0.06]" : "hover:bg-white/[0.03]",
                      )}
                    >
                      <result.icon
                        className={cn(
                          "h-4 w-4 shrink-0",
                          active ? "text-primary" : "text-muted-foreground",
                        )}
                        aria-hidden
                        strokeWidth={1.75}
                      />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-[12.5px] font-medium text-foreground">
                          {result.label}
                        </span>
                        <span className="block truncate text-[10.5px] text-muted-foreground">
                          {result.hint}
                        </span>
                      </span>
                      {active ? (
                        <ArrowRight className="h-3.5 w-3.5 shrink-0 text-muted-foreground" aria-hidden />
                      ) : null}
                    </button>
                  );
                })}
              </div>
            ))
          )}
        </div>

        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-border px-4 py-2 text-[10px] text-muted-foreground">
          <span className="flex items-center gap-1">
            <Kbd>↑</Kbd>
            <Kbd>↓</Kbd>
            Navigate
          </span>
          <span className="flex items-center gap-1">
            <Kbd>↵</Kbd>
            Open
          </span>
          <span className="flex items-center gap-1">
            <Kbd>Esc</Kbd>
            Close
          </span>
          <span className="ml-auto flex items-center gap-1.5">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" aria-hidden />
            Live scan results
          </span>
        </div>
      </DialogContent>
    </Dialog>
  );
}
