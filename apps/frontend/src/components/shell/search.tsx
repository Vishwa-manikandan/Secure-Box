"use client";

import { useRouter } from "next/navigation";
import { memo, useCallback, useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import { FolderGit2, ScanLine, Search as SearchIcon, ShieldCheck, type LucideIcon } from "lucide-react";

import { NAV } from "@/components/shell/nav";
import { Notice } from "@/components/ui/primitives";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import type { Page, Project, Rule, ScanSummary } from "@/lib/api";
import { api, messageOf } from "@/lib/client";
import { cn } from "@/lib/utils";

interface Entry {
  key: string;
  href: string;
  title: string;
  note: string;
  icon: LucideIcon;
}

const RESULTS = 12;
const PROJECTS = 200;
const TYPING_PAUSE_MS = 200;
// Making a new formatter for every row is slow.
const WHEN = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" });

function projectEntry(project: Project): Entry {
  return {
    key: `project-${project.id}`,
    href: `/projects/${project.id}`,
    title: project.name,
    note: project.repository_name ?? "Uploaded project",
    icon: FolderGit2,
  };
}

const PAGES: Entry[] = NAV.map((item) => ({
  key: `page-${item.href}`,
  href: item.href,
  title: item.label,
  note: "Page",
  icon: item.icon,
}));

const Result = memo(function Result({
  entry,
  index,
  active,
  onPick,
  onPoint,
}: {
  entry: Entry;
  index: number;
  active: boolean;
  onPick: (entry: Entry) => void;
  onPoint: (index: number) => void;
}) {
  return (
    <li
      id={`result-${index}`}
      role="option"
      aria-selected={active}
      onClick={() => onPick(entry)}
      onMouseMove={() => onPoint(index)}
      className={cn(
        "flex cursor-pointer items-center gap-3 rounded-2xl px-3 py-2.5",
        active && "bg-fill",
      )}
    >
      <entry.icon className="h-4 w-4 shrink-0 text-muted" aria-hidden />
      <span className="min-w-0 flex-1 truncate text-sm font-medium">{entry.title}</span>
      <span className="max-w-[45%] truncate text-xs text-muted">{entry.note}</span>
    </li>
  );
});

export function Search() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [entries, setEntries] = useState<Entry[]>(PAGES);
  /** True when there are more projects than were loaded. */
  const [more, setMore] = useState(false);
  const [found, setFound] = useState<Entry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState(0);
  const list = useRef<HTMLUListElement>(null);

  const show = useCallback(() => {
    setQuery("");
    setActive(0);
    setError(null);
    setOpen(true);
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        show();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [show]);

  useEffect(() => {
    if (!open) return;
    Promise.all([
      api<Page<Project>>(`/projects?limit=${PROJECTS}`),
      api<Page<ScanSummary>>("/scans?limit=100"),
      api<{ rules: Rule[] }>("/rules"),
    ])
      .then(([projects, scans, catalog]) => {
        setMore(projects.total > projects.items.length);
        setEntries([
          ...PAGES,
          ...projects.items.map(projectEntry),
          ...scans.items.map((scan) => ({
            key: `scan-${scan.id}`,
            href: `/scans/${scan.id}`,
            title: scan.label ?? scan.target_name,
            note: `Scan · ${WHEN.format(new Date(scan.created_at))}`,
            icon: ScanLine,
          })),
          ...catalog.rules.map((rule) => ({
            key: `rule-${rule.id}`,
            href: `/rules?q=${encodeURIComponent(rule.id)}`,
            title: rule.title,
            note: `Rule · ${rule.id}`,
            icon: ShieldCheck,
          })),
        ]);
      })
      .catch((reason: unknown) => setError(messageOf(reason)));
  }, [open]);

  useEffect(() => {
    const text = query.trim();
    if (!open || !more || !text) return;
    let current = true;
    const timer = window.setTimeout(() => {
      api<Page<Project>>(`/projects?limit=${RESULTS}&q=${encodeURIComponent(text.slice(0, 200))}`)
        .then(({ items }) => {
          if (current) setFound(items.map(projectEntry));
        })
        .catch(() => undefined);
    }, TYPING_PAUSE_MS);
    return () => {
      current = false;
      window.clearTimeout(timer);
    };
  }, [open, more, query]);

  // The box answers each key at once; the list follows when there is time.
  const settled = useDeferredValue(query);
  const results = useMemo(() => {
    const words = settled.toLowerCase().split(/\s+/).filter(Boolean);
    const matches = new Map<string, Entry>();
    for (const entry of words.length > 0 ? [...entries, ...found] : entries) {
      const text = `${entry.title} ${entry.note}`.toLowerCase();
      if (words.every((word) => text.includes(word))) matches.set(entry.key, entry);
      if (matches.size === RESULTS) break;
    }
    return [...matches.values()];
  }, [entries, found, settled]);

  const go = useCallback(
    (entry: Entry | undefined) => {
      if (!entry) return;
      setOpen(false);
      router.push(entry.href);
    },
    [router],
  );

  function onKeyDown(event: React.KeyboardEvent) {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      const next = Math.max(0, Math.min(results.length - 1, active + step));
      setActive(next);
      list.current?.children[next]?.scrollIntoView({ block: "nearest" });
    } else if (event.key === "Enter") {
      event.preventDefault();
      go(results[active]);
    }
  }

  return (
    <>
      <button
        type="button"
        onClick={show}
        aria-label="Search"
        className="flex h-12 w-12 items-center justify-center gap-3 rounded-full bg-white text-sm text-ink-soft shadow-pill hover:bg-fill lg:w-[300px] lg:justify-start lg:px-5"
      >
        <SearchIcon className="h-4 w-4 shrink-0" aria-hidden />
        <span className="hidden flex-1 truncate text-left lg:block">Search projects and rules…</span>
        <kbd className="hidden rounded-lg bg-fill px-2 py-0.5 font-sans text-xs text-muted lg:block">
          ⌘K
        </kbd>
      </button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="top-[10vh] max-w-xl translate-y-0 p-3" hideClose>
          <DialogTitle className="sr-only">Search</DialogTitle>
          <DialogDescription className="sr-only">
            Find a project, scan, rule or page.
          </DialogDescription>
          <input
            autoFocus
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setActive(0);
            }}
            onKeyDown={onKeyDown}
            role="combobox"
            aria-expanded
            aria-controls="search-results"
            aria-activedescendant={results[active] ? `result-${active}` : undefined}
            aria-label="Search"
            placeholder="Search projects, scans, rules…"
            className="field h-12"
          />
          {error ? (
            <div className="mt-2">
              <Notice>{error}</Notice>
            </div>
          ) : null}
          <ul
            ref={list}
            id="search-results"
            role="listbox"
            aria-label="Results"
            className="mt-2 max-h-[55vh] overflow-y-auto"
          >
            {results.map((entry, index) => (
              <Result
                key={entry.key}
                entry={entry}
                index={index}
                active={index === active}
                onPick={go}
                onPoint={setActive}
              />
            ))}
          </ul>
          {results.length === 0 ? (
            <p className="px-3 py-8 text-center text-muted">Nothing matches “{query}”.</p>
          ) : null}
        </DialogContent>
      </Dialog>
    </>
  );
}
