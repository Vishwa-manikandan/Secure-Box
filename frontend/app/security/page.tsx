"use client";
import { useState } from 'react';
import { FindingsPanel } from '@/components/FindingsPanel';
import { OverviewPage } from '@/components/OverviewPage';
import { Wallet } from '@/components/wallet/Wallet';
import { openFindings } from '@/lib/api';
import { useOverview } from '@/lib/use-overview';
import type { CardFinish, Severity } from '@/types';

const SEVERITIES: { id: Severity; finish: CardFinish }[] = [
  { id: 'Critical', finish: 'ember' },
  { id: 'High', finish: 'plum' },
  { id: 'Medium', finish: 'cobalt' },
  { id: 'Low', finish: 'pine' },
];

export default function SecurityCenter() {
  const { overview, error, refresh } = useOverview();
  const [severity, setSeverity] = useState<string | null>(null);
  const open = openFindings(overview?.findings ?? []);
  const findings = severity ? open.filter((f) => f.severity === severity) : open;
  const nothingScanned = !overview?.repositories.some((r) => r.scanned);

  const cards = SEVERITIES.map(({ id, finish }) => {
    const matching = open.filter((f) => f.severity === id);
    const repositories = new Set(matching.map((f) => f.repositoryId)).size;
    return {
      id,
      name: id,
      finish,
      mark: nothingScanned ? '–' : matching.length,
      detail: `In ${repositories} ${repositories === 1 ? 'repository' : 'repositories'}`,
      markDetail: `${matching.length} open`,
    };
  });

  return (
    <OverviewPage title="Security Center" overview={overview} error={error} refresh={refresh}>
      <Wallet
        cards={cards}
        value={nothingScanned ? '–' : findings.length}
        label={severity ? `${severity} and open` : 'Open findings'}
        selectedId={severity}
        onSelect={setSeverity}
      />
      <FindingsPanel
        title={severity ? `${severity} findings` : 'Needs attention'}
        findings={findings}
        emptyText={nothingScanned ? 'Findings appear here after the first scan completes.' : 'Nothing open here.'}
      />
    </OverviewPage>
  );
}
