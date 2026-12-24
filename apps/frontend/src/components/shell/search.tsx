"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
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

const PAGES: Entry[] = NAV.map((item) => ({
  key: `page-${item.href}`,
  href: item.href,
  title: item.label,
  note: "Page",
  icon: item.icon,
}));

export function Search() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [entries, setEntries] = useState<Entry[]>(PAGES);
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
      api<Page<Project>>("/projects?limit=200"),
      api<Page<ScanSummary>>("/scans?limit=100"),
      api<{ rules: Rule[] }>("/rules"),
    ])
      .then(([projects, scans, catalog]) =>
        setEntries([
          ...PAGES,
          ...projects.items.map((project) => ({
            key: `project-${project.id}`,
            href: `/projects/${project.id}`,
            title: project.name,
            note: project.repository_name ?? "Uploaded project",
            icon: FolderGit2,
          })),
          ...scans.items.map((scan) => ({
            key: `scan-${scan.id}`,
            href: `/scans/${scan.id}`,
            title: scan.label ?? scan.target_name,
            note: `Scan · ${new Date(scan.created_at).toLocaleString("en", { dateStyle: "medium", timeStyle: "short" })}`,
            icon: ScanLine,
          })),
          ...catalog.rules.map((rule) => ({
            key: `rule-${rule.id}`,
            href: `/rules?q=${encodeURIComponent(rule.id)}`,
            title: rule.title,
            note: `Rule · ${rule.id}`,
            icon: ShieldCheck,
          })),
        ]),
      )
      .catch((reason: unknown) => setError(messageOf(reason)));
  }, [open]);

  const results = useMemo(() => {
    const words = query.toLowerCase().split(/\s+/).filter(Boolean);
    return entries
      .filter((entry) => {
        const text = `${entry.title} ${entry.note}`.toLowerCase();
        return words.every((word) => text.includes(word));
      })
      .slice(0, 12);
  }, [entries, query]);

  function go(entry: Entry | undefined) {
    if (!entry) return;
    setOpen(false);
    router.push(entry.href);
  }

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
              <li
                key={entry.key}
                id={`result-${index}`}
                role="option"
                aria-selected={index === active}
                onClick={() => go(entry)}
                onMouseMove={() => setActive(index)}
                className={cn(
                  "flex cursor-pointer items-center gap-3 rounded-2xl px-3 py-2.5",
                  index === active && "bg-fill",
                )}
              >
                <entry.icon className="h-4 w-4 shrink-0 text-muted" aria-hidden />
                <span className="min-w-0 flex-1 truncate text-sm font-medium">{entry.title}</span>
                <span className="max-w-[45%] truncate text-xs text-muted">{entry.note}</span>
              </li>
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
