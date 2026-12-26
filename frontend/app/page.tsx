"use client";
import { useState } from 'react';
import { FindingsPanel } from '@/components/FindingsPanel';
import { OverviewPage } from '@/components/OverviewPage';
import { Button } from '@/components/ui/Button';
import { Wallet } from '@/components/wallet/Wallet';
import { describeScan, isScanning, openFindings, startScan } from '@/lib/api';
import { useOverview } from '@/lib/use-overview';

export default function Dashboard() {
  const { overview, error, refresh } = useOverview();
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [scanError, setScanError] = useState<string | null>(null);

  const repositories = overview?.repositories ?? [];
  const selected = repositories.find((r) => r.id === selectedId);
  const findingsOf = (id: number) => (overview?.findings ?? []).filter((f) => f.repositoryId === id);
  const findings = selected ? findingsOf(selected.id) : overview?.findings ?? [];
  const nothingScanned = selected ? !selected.scanned : !repositories.some((r) => r.scanned);

  const cards = repositories.map((r) => {
    const open = openFindings(findingsOf(r.id)).length;
    return {
      id: String(r.id),
      name: r.name,
      finish: r.finish,
      mark: r.scanned ? open : '–',
      detail: describeScan(r),
      markDetail: r.scanned ? `${open} open` : 'No results',
    };
  });

  const select = (id: number | null) => {
    setSelectedId(id);
    setScanError(null);
  };

  const scan = async (id: number) => {
    setScanError(null);
    try {
      await startScan(id);
    } catch (e) {
      setScanError((e as Error).message);
    }
    await refresh();
  };

  return (
    <OverviewPage title="Dashboard" overview={overview} error={error} refresh={refresh} onAdded={select}>
      <Wallet
        cards={cards}
        value={nothingScanned ? '–' : openFindings(findings).length}
        label={selected ? `Open in ${selected.name}` : 'Open findings'}
        selectedId={selected ? String(selected.id) : null}
        onSelect={(id) => select(id === null ? null : Number(id))}
      />
      <FindingsPanel
        title={selected ? selected.name : 'All findings'}
        findings={findings}
        emptyText={nothingScanned ? 'Findings appear here after the first scan completes.' : 'No secrets found in the latest scan.'}
        note={scanError ?? selected?.lastScan?.summary}
        action={selected && (
          <Button quiet disabled={isScanning(selected)} onClick={() => scan(selected.id)}>
            {isScanning(selected) ? 'Scanning' : 'Scan again'}
          </Button>
        )}
      />
    </OverviewPage>
  );
}
