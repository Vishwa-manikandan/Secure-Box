"use client";
import { useState } from 'react';
import { Search } from 'lucide-react';
import type { Finding } from '@/types';
import { REPOSITORIES } from '@/lib/sample-data';
import { FindingRow } from './ui/FindingRow';

const repositoryName = (f: Finding) => REPOSITORIES.find((r) => r.id === f.repositoryId)?.name ?? '';

export const FindingsPanel = ({ title, findings }: { title: string; findings: Finding[] }) => {
  const [query, setQuery] = useState('');
  const needle = query.trim().toLowerCase();
  const shown = findings.filter((f) => `${f.title} ${repositoryName(f)} ${f.file} ${f.severity}`.toLowerCase().includes(needle));

  return (
    <section className="min-w-0">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
        <h2 className="text-xl font-semibold tracking-tight">{title}</h2>
        <label className="relative w-full sm:w-60">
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
      </div>
      <div className="rounded-[20px] bg-card border border-border overflow-hidden divide-y divide-border">
        {shown.map((f) => <FindingRow key={f.id} finding={f} repository={repositoryName(f)} />)}
        {shown.length === 0 && (
          <p className="p-6 text-sm text-muted-foreground">
            {needle ? `Nothing matches “${query.trim()}”. Try a file name or a severity.` : 'No findings here.'}
          </p>
        )}
      </div>
    </section>
  );
};
