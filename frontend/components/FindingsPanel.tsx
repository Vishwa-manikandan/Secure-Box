"use client";
import { useState, type ReactNode } from 'react';
import { Search } from 'lucide-react';
import type { Finding } from '@/types';
import { FindingRow } from './ui/FindingRow';

interface FindingsPanelProps {
  title: string;
  findings: Finding[];
  emptyText: string;
  note?: string | null;
  action?: ReactNode;
}

export const FindingsPanel = ({ title, findings, emptyText, note, action }: FindingsPanelProps) => {
  const [query, setQuery] = useState('');
  const needle = query.trim().toLowerCase();
  const shown = findings.filter((f) =>
    `${f.title} ${f.repository}/${f.file} ${f.severity}`.toLowerCase().includes(needle),
  );

  return (
    <section className="min-w-0">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
        <h2 className="text-xl font-semibold tracking-tight">{title}</h2>
        <div className="flex gap-2 w-full sm:w-auto">
          <label className="relative flex-1 sm:w-60">
            <span className="sr-only">Search findings</span>
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search findings"
              className="w-full h-10 pl-10 pr-3 rounded-full bg-card border border-border text-sm placeholder:text-muted-foreground"
            />
          </label>
          {action}
        </div>
      </div>
      {note && <p className="mb-3 text-sm text-muted-foreground">{note}</p>}
      <div className="rounded-[20px] bg-card border border-border overflow-hidden divide-y divide-border">
        {shown.map((f) => <FindingRow key={f.id} finding={f} />)}
        {shown.length === 0 && (
          <p className="p-6 text-sm text-muted-foreground">
            {needle && findings.length > 0
              ? `Nothing matches “${query.trim()}”. Try a file name or a severity.`
              : emptyText}
          </p>
        )}
      </div>
    </section>
  );
};
