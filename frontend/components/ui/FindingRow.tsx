import { ChevronDown } from 'lucide-react';
import type { Finding } from '@/types';
import { SeverityIndicator } from './SeverityIndicator';
import { cn } from '@/lib/utils';

export const FindingRow = ({ finding }: { finding: Finding }) => (
  <details className="group">
    <summary className="flex items-center gap-4 px-5 py-4 list-none [&::-webkit-details-marker]:hidden hover:bg-background/60 -outline-offset-4">
      <div className="min-w-0 flex-1">
        <p className={cn('font-medium', finding.status !== 'Open' && 'text-muted-foreground')}>{finding.title}</p>
        <p className="text-sm text-muted-foreground break-words">{finding.repository}/{finding.file}, line {finding.line}</p>
      </div>
      <div className="flex flex-col sm:flex-row items-end sm:items-center gap-1 sm:gap-4">
        <SeverityIndicator severity={finding.severity} />
        <span className="text-sm text-muted-foreground sm:w-14">{finding.status}</span>
      </div>
      <ChevronDown aria-hidden className="w-4 h-4 shrink-0 text-muted-foreground group-open:rotate-180" />
    </summary>
    <div className="px-5 pb-5 text-sm max-w-[65ch] space-y-1">
      <p>{finding.description}</p>
      {finding.evidence && <p className="text-muted-foreground">Value found: {finding.evidence}</p>}
    </div>
  </details>
);
