"use client";
import { useState } from 'react';
import { FindingsPanel } from '@/components/FindingsPanel';
import { Wallet } from '@/components/wallet/Wallet';
import { FINDINGS, REPOSITORIES, openFindings } from '@/lib/sample-data';
import type { CardFinish, Severity } from '@/types';

const SEVERITIES: { id: Severity; finish: CardFinish }[] = [
  { id: 'Critical', finish: 'ember' },
  { id: 'High', finish: 'plum' },
  { id: 'Medium', finish: 'cobalt' },
];

export default function SecurityCenter() {
  const [severity, setSeverity] = useState<string | null>(null);
  const open = openFindings(FINDINGS);
  const findings = severity ? open.filter((f) => f.severity === severity) : open;

  const cards = SEVERITIES.map(({ id, finish }) => {
    const matching = open.filter((f) => f.severity === id);
    const repositories = REPOSITORIES.filter((r) => matching.some((f) => f.repositoryId === r.id)).length;
    return {
      id, name: id, finish, mark: matching.length,
      detail: `In ${repositories} ${repositories === 1 ? 'repository' : 'repositories'}`,
      markDetail: `${matching.length} open`,
    };
  });

  return (
    <>
      <header className="flex flex-wrap items-baseline justify-between gap-x-4 mb-6 lg:mb-8">
        <h1 className="text-3xl font-semibold tracking-tight">Security Center</h1>
        <p className="text-sm text-muted-foreground">Showing sample data</p>
      </header>
      <div className="grid gap-8 xl:grid-cols-[minmax(0,420px)_minmax(0,1fr)] xl:gap-10 items-start">
        <Wallet
          cards={cards}
          value={findings.length}
          label={severity ? `${severity} and open` : 'Open findings'}
          selectedId={severity}
          onSelect={setSeverity}
        />
        <FindingsPanel title={severity ? `${severity} findings` : 'Needs attention'} findings={findings} />
      </div>
    </>
  );
}
