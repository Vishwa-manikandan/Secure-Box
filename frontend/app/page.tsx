"use client";
import { useState } from 'react';
import { FindingsPanel } from '@/components/FindingsPanel';
import { Wallet } from '@/components/wallet/Wallet';
import { FINDINGS, REPOSITORIES, openFindings } from '@/lib/sample-data';

export default function Dashboard() {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selected = REPOSITORIES.find((r) => r.id === selectedId);
  const findings = selected ? FINDINGS.filter((f) => f.repositoryId === selected.id) : FINDINGS;

  const cards = REPOSITORIES.map((r) => {
    const open = openFindings(FINDINGS.filter((f) => f.repositoryId === r.id)).length;
    return { id: r.id, name: r.name, finish: r.finish, mark: open, detail: `Scanned ${r.lastScan}`, markDetail: `${open} open` };
  });

  return (
    <>
      <header className="flex flex-wrap items-baseline justify-between gap-x-4 mb-6 lg:mb-8">
        <h1 className="text-3xl font-semibold tracking-tight">Dashboard</h1>
        <p className="text-sm text-muted-foreground">Showing sample data</p>
      </header>
      <div className="grid gap-8 xl:grid-cols-[minmax(0,420px)_minmax(0,1fr)] xl:gap-10 items-start">
        <Wallet
          cards={cards}
          value={openFindings(findings).length}
          label={selected ? `Open in ${selected.name}` : 'Open findings'}
          selectedId={selectedId}
          onSelect={setSelectedId}
        />
        <FindingsPanel title={selected ? selected.name : 'All findings'} findings={findings} />
      </div>
    </>
  );
}
